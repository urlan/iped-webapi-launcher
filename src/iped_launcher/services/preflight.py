"""Checks done before starting the servers (SPEC PRE-01..08) and server planning."""
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from ..domain.command import iped_root_from_jar
from ..domain.issues import FixKind, Issue, Severity
from ..domain.java_version import MIN_JAVA, JavaCandidate
from ..domain.models import AppConfig, CaseSource, normalize_path
from ..domain.plans import PreflightResult, ServerPlan
from ..domain.validation import find_id_problems, is_valid_host, is_valid_port
from ..domain.versions import CaseRuntime, VersionInfo, are_compatible, group_by_version
from . import network
from .case_discovery import is_case_folder, missing_parts
from .java_locator import find_java
from .version_reader import inspect_case, read_jar_versions

JavaFinder = Callable[[Optional[Path], List[str]], Tuple[Optional[JavaCandidate], List[JavaCandidate]]]


@dataclass
class PreflightDeps:
    """Injectable system access, replaced in tests."""

    java_finder: JavaFinder = lambda root, cases: find_java(root, cases)
    jar_versions: Callable[[Path], VersionInfo] = read_jar_versions
    case_inspector: Callable[[str], CaseRuntime] = inspect_case
    port_free: Callable[[str, int], bool] = network.is_port_free
    host_local: Callable[[str], bool] = network.is_local_host


def _issue(code, title, cause, solution, fix=FixKind.NONE, target="", severity=Severity.ERROR) -> Issue:
    return Issue(code, title, cause, solution, severity, fix, target=target)


def check_cases(cases: List[CaseSource]) -> List[Issue]:
    """PRE-01, PRE-02, PRE-03."""
    if not cases:
        return [_issue("PRE-01", "Nenhum caso na lista", "A lista de casos está vazia.",
                       "Adicionar pelo menos uma pasta de caso do IPED.", FixKind.ADD_CASES)]
    issues = [_case_issue(c) for c in cases]
    issues = [i for i in issues if i]
    issues += [_issue("PRE-03", "Nome de caso inválido ou repetido", problem,
                      "Usar só letras minúsculas, números, '-' e '_', sem repetir.", FixKind.RENAME_DUPLICATES)
               for problem in find_id_problems(cases)]
    return issues


def _case_issue(case: CaseSource) -> Optional[Issue]:
    if not Path(case.path).is_dir():
        return _issue("PRE-02", f"Pasta do caso '{case.id}' não encontrada",
                      f"A pasta {case.path} não existe ou o disco está desconectado.",
                      "Conectar o disco ou remover o caso da lista.", FixKind.REMOVE_CASE, case.path)
    if not is_case_folder(case.path):
        missing = ", ".join(missing_parts(case.path))
        return _issue("PRE-02", f"'{case.id}' não é um caso do IPED",
                      f"A pasta {case.path} não contém: {missing}.",
                      "Escolher a pasta do caso (a que contém a subpasta 'iped') ou remover o caso.",
                      FixKind.REMOVE_CASE, case.path)
    return None


def check_jar(config: AppConfig) -> List[Issue]:
    """PRE-04."""
    if config.jar_path and Path(config.jar_path).is_file():
        return []
    fix = FixKind.SELECT_JAR if config.jar_manual else FixKind.SEARCH_JAR
    where = config.jar_path or "(nenhum caminho definido)"
    return [_issue("PRE-04", "iped-webapi.jar não encontrado", f"O arquivo não existe: {where}.",
                   "Procurar o jar nos discos ou informar o caminho manualmente.", fix)]


def check_network(config: AppConfig, deps: PreflightDeps) -> List[Issue]:
    """PRE-07 (host and port values)."""
    host, port = config.network.effective_host(), config.network.effective_port()
    if not is_valid_host(host):
        return [_issue("PRE-07", "IP inválido", f"'{host}' não é um IP ou nome de máquina válido.",
                       "Usar o IP 0.0.0.0.", FixKind.USE_ANY_HOST)]
    if not is_valid_port(port):
        return [_issue("PRE-07", "Porta inválida", f"A porta {port} não está entre 1 e 65535.",
                       "Usar a próxima porta livre.", FixKind.CHANGE_PORT)]
    if not deps.host_local(host):
        return [_issue("PRE-07", "IP não pertence a esta máquina",
                       f"O IP {host} não é de nenhuma placa de rede deste computador.",
                       "Usar o IP 0.0.0.0 (todas as placas de rede).", FixKind.USE_ANY_HOST)]
    return []


class Preflight:
    """Runs every check and, when all pass, plans the servers."""

    def __init__(self, deps: PreflightDeps = None):
        self.deps = deps or PreflightDeps()

    def run(self, config: AppConfig) -> PreflightResult:
        """Return issues and server plans."""
        issues = check_cases(config.cases) + check_jar(config) + check_network(config, self.deps)
        if any(i.is_error for i in issues):
            return PreflightResult(issues)
        runtimes = {normalize_path(c.path): self.deps.case_inspector(c.path) for c in config.cases}
        jar_versions = self.deps.jar_versions(Path(config.jar_path))
        groups, issues = self._groups(config, runtimes, jar_versions)
        if issues:
            return PreflightResult(issues)
        plans, issues = self._plans(config, groups, runtimes, jar_versions)
        return PreflightResult(issues, plans)

    def _groups(self, config, runtimes, jar_versions):
        bad = [c for c in config.cases if not are_compatible(runtimes[normalize_path(c.path)].versions, jar_versions)]
        if not bad:
            return [(jar_versions.key(), config.cases)], []
        if not config.per_version_servers:
            return [], [_mismatch_issue(bad, runtimes, jar_versions)]
        good = [c for c in config.cases if c not in bad]
        return ([(jar_versions.key(), good)] if good else []) + group_by_version(bad, runtimes), []

    def _plans(self, config, groups, runtimes, jar_versions):
        host, base_port = config.network.effective_host(), config.network.effective_port()
        plans, issues = [], []
        for index, (label, cases) in enumerate(groups):
            jar, versions, case_javas = _jar_for(config, cases, runtimes, jar_versions)
            if not jar:
                issues.append(_no_own_jar_issue(label, cases))
                continue
            java, java_issue = self._java(Path(jar), case_javas)
            issues += [java_issue] if java_issue else []
            plans.append(ServerPlan(label, jar, java, host, base_port + index, cases, versions))
        issues += self._port_issues(plans)
        return plans, issues

    def _java(self, jar: Path, case_javas: List[str]):
        best, probed = self.deps.java_finder(iped_root_from_jar(jar), case_javas)
        if best:
            return best, None
        old = [c for c in probed if c.major]
        if old:
            text = ", ".join(f"Java {c.version_text or c.major}" for c in old)
            return None, _issue("PRE-06", "Java desatualizado",
                                f"Encontrado: {text}. O IPED precisa do Java {MIN_JAVA} ou superior.",
                                "Instalar o Java 11 pelo winget.", FixKind.INSTALL_JAVA)
        return None, _issue("PRE-05", "Java não encontrado",
                            "Não existe Java nesta máquina nem dentro da pasta do IPED.",
                            "Instalar o Java 11 pelo winget.", FixKind.INSTALL_JAVA)

    def _port_issues(self, plans: List[ServerPlan]) -> List[Issue]:
        busy = [p.port for p in plans if not is_valid_port(p.port) or not self.deps.port_free(p.host, p.port)]
        if not busy:
            return []
        ports = ", ".join(str(p) for p in busy)
        return [_issue("PRE-08", f"Porta {ports} ocupada", f"Outro programa já usa a porta {ports}.",
                       "Usar a próxima porta livre.", FixKind.CHANGE_PORT)]


def _jar_for(config: AppConfig, cases, runtimes: Dict[str, CaseRuntime], jar_versions: VersionInfo):
    first = runtimes[normalize_path(cases[0].path)]
    if are_compatible(first.versions, jar_versions):
        return config.jar_path, jar_versions, []
    for case in cases:
        runtime = runtimes[normalize_path(case.path)]
        if runtime.own_jar:
            return runtime.own_jar, runtime.versions, [runtime.own_java] if runtime.own_java else []
    return None, first.versions, []


def _mismatch_issue(bad, runtimes, jar_versions: VersionInfo) -> Issue:
    names = "; ".join(f"{c.id} ({runtimes[normalize_path(c.path)].versions.label()})" for c in bad)
    return _issue("PRE-09", "Casos de outra versão do IPED/Lucene",
                  f"O jar escolhido é {jar_versions.label()}. Estes casos são de outra versão: {names}.",
                  "Iniciar um servidor por versão. Cada servidor usa o jar que está dentro do próprio caso "
                  "(pasta iped\\lib) e uma porta própria.", FixKind.PER_VERSION_SERVERS)


def _no_own_jar_issue(label: str, cases) -> Issue:
    names = ", ".join(c.id for c in cases)
    return _issue("PRE-10", f"Falta o IPED da versão {label}",
                  f"Os casos {names} são da versão {label} e não contêm iped\\lib\\iped-webapi.jar.",
                  f"Instalar o IPED da versão {label} e escolher o iped-webapi.jar dele, "
                  "ou remover esses casos da lista.")
