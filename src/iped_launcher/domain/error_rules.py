"""Runtime log analysis: known error patterns of iped-webapi.jar (SPEC ERR, FIX-01)."""
import re
from dataclasses import dataclass
from typing import Iterable, List, Optional, Pattern

from .issues import FixKind, Issue


@dataclass(frozen=True)
class ErrorRule:
    """A known error: regex to find it and the text shown to the user."""

    code: str
    pattern: Pattern
    title: str
    cause: str
    solution: str
    fix: FixKind = FixKind.NONE
    target: Optional[Pattern] = None


def _rx(text: str) -> Pattern:
    return re.compile(text, re.IGNORECASE)


RULES: List[ErrorRule] = [
    ErrorRule("ERR-01", _rx(r"UnsupportedClassVersionError|compiled by a more recent version|"
                            r"Unsupported major\.minor version"),
              "Java desatualizado",
              "O iped-webapi.jar precisa do Java 11 ou superior. O Java usado é mais antigo.",
              "Instalar o Java 11 (Eclipse Temurin) pelo winget.", FixKind.INSTALL_JAVA),
    ErrorRule("ERR-02", _rx(r"Unable to access jarfile"),
              "Arquivo jar não encontrado",
              "O Java não consegue abrir o iped-webapi.jar no caminho informado.",
              "Escolher de novo o caminho do iped-webapi.jar.", FixKind.SELECT_JAR),
    ErrorRule("ERR-03", _rx(r"Address already in use|address in use|BindException(?!.*(?:Cannot assign|requested address))"),
              "Porta ocupada",
              "Outro programa já usa a porta escolhida nesta máquina.",
              "Usar a próxima porta livre.", FixKind.CHANGE_PORT),
    ErrorRule("ERR-04", _rx(r"Cannot assign requested address|requested address is not valid"),
              "IP não pertence a esta máquina",
              "O IP informado não é de nenhuma placa de rede deste computador.",
              "Usar o IP 0.0.0.0 (todas as placas de rede).", FixKind.USE_ANY_HOST),
    ErrorRule("ERR-05", _rx(r"Index not found"),
              "Caso sem índice",
              "A pasta do caso não contém o índice do IPED (iped\\index).",
              "Remover o caso da lista ou escolher a pasta correta do caso.",
              FixKind.REMOVE_CASE, _rx(r"Index not found:\s*(.+)")),
    ErrorRule("ERR-06", _rx(r"duplicated id"),
              "Nome de caso repetido",
              "Dois casos têm o mesmo nome (id).",
              "Renomear os casos repetidos.", FixKind.RENAME_DUPLICATES),
    ErrorRule("ERR-07", _rx(r"Image not found|ImageNotFound|Imagem n.o encontrada"),
              "Imagem de evidência não encontrada",
              "O caso aponta para uma imagem (E01, dd, etc.) que mudou de lugar ou está em um disco desconectado.",
              "Conectar o disco da imagem ou colocar a imagem no caminho original.",
              FixKind.NONE, _rx(r"(?:Image not found|ImageNotFound|encontrada):?\s*(.+)")),
    ErrorRule("ERR-08", _rx(r"OutOfMemoryError"),
              "Memória insuficiente",
              "O Java ficou sem memória para carregar os casos.",
              "Aumentar a memória máxima do Java (-Xmx).", FixKind.INCREASE_MEMORY),
    ErrorRule("ERR-09", _rx(r"IndexFormatTooOldException|IndexFormatTooNewException|"
                            r"Could not load codec|does not support codec|unknown codec"),
              "Caso indexado com outra versão do Lucene",
              "O caso foi processado por uma versão do IPED (Lucene) diferente da versão deste jar.",
              "Iniciar um servidor por versão. Cada servidor usa o jar do próprio caso.",
              FixKind.PER_VERSION_SERVERS),
    ErrorRule("ERR-10", _rx(r"LockObtainFailedException|database is locked|"
                            r"being used by another process|sendo usado por outro processo"),
              "Caso em uso por outro programa",
              "Outro programa (por exemplo, o IPED aberto ou outro servidor) bloqueia os arquivos do caso.",
              "Fechar o outro programa que usa o caso e tentar de novo."),
    ErrorRule("ERR-11", _rx(r"ParseException|Unexpected character"),
              "Arquivo de casos inválido",
              "O arquivo sources.json não pôde ser lido.",
              "Tentar de novo. A ferramenta grava o arquivo outra vez."),
    ErrorRule("ERR-12", _rx(r"NoClassDefFoundError|ClassNotFoundException|"
                            r"Could not find or load main class"),
              "Bibliotecas do IPED não encontradas",
              "O iped-webapi.jar está fora da pasta lib da instalação do IPED.",
              "Escolher o iped-webapi.jar original, dentro da pasta lib do IPED.", FixKind.SELECT_JAR),
    ErrorRule("ERR-13", _rx(r"AccessDeniedException|Access is denied|Acesso negado|Permission denied"),
              "Sem permissão de acesso",
              "O Windows bloqueou o acesso a um arquivo ou pasta do caso.",
              "Reiniciar a ferramenta como administrador.", FixKind.RUN_AS_ADMIN),
    ErrorRule("ERR-15", _rx(r"CorruptIndexException"),
              "Índice do caso corrompido",
              "Os arquivos do índice do caso estão danificados ou incompletos.",
              "Copiar o caso de novo a partir do original ou reprocessar o caso no IPED."),
    ErrorRule("ERR-16", _rx(r"Invalid maximum heap size|Could not reserve enough space|"
                            r"Could not create the Java Virtual Machine"),
              "Memória do Java inválida",
              "O valor de memória máxima (-Xmx) não é aceito por este Java.",
              "Usar a memória padrão do Java.", FixKind.RESET_MEMORY),
    ErrorRule("ERR-17", _rx(r"UnsatisfiedLinkError"),
              "Biblioteca nativa não carregou",
              "Uma DLL do IPED (por exemplo, do Sleuthkit) não carregou. "
              "Normalmente falta o Visual C++ Redistributable ou o jar está fora da pasta do IPED.",
              "Usar o iped-webapi.jar da pasta lib do IPED e instalar o Visual C++ Redistributable x64."),
]


def _first_match(rule: ErrorRule, lines: List[str]) -> Optional[str]:
    return next((line for line in lines if rule.pattern.search(line)), None)


def _target(rule: ErrorRule, line: str) -> str:
    if rule.target is None:
        return ""
    match = rule.target.search(line)
    return match.group(1).strip() if match else ""


def _to_issue(rule: ErrorRule, line: str) -> Issue:
    return Issue(rule.code, rule.title, rule.cause, rule.solution, fix=rule.fix,
                 evidence=line.strip(), target=_target(rule, line))


def analyze_log(lines: Iterable[str]) -> List[Issue]:
    """Return one issue per known error found in the log."""
    lines = list(lines)
    issues = []
    for rule in RULES:
        line = _first_match(rule, lines)
        if line is not None:
            issues.append(_to_issue(rule, line))
    return issues


def unknown_failure(lines: Iterable[str], exit_code: int) -> Issue:
    """Issue for a process that ended without a known pattern (ERR-14)."""
    lines = [line for line in lines if line.strip()]
    evidence = next((l for l in reversed(lines) if "exception" in l.lower() or "error" in l.lower()),
                    lines[-1] if lines else "")
    return Issue("ERR-14", "O servidor terminou com erro",
                 f"O processo Java terminou com o código {exit_code}. A causa não é um erro conhecido.",
                 "Copiar a pergunta para uma IA ou ver o log completo.", evidence=evidence.strip())
