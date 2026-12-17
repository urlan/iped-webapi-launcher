"""Start/stop flow: preflight, processes, health polling and diagnostics (SPEC RUN, FIX)."""
import subprocess
import time
from copy import deepcopy
from typing import List

from PySide6.QtCore import QObject, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import QMessageBox

from ..domain.ai_prompt import DiagnosticContext, build_ai_prompt
from ..domain.command import network_url
from ..domain.error_rules import analyze_log, unknown_failure
from ..domain.issues import FixKind, Issue
from ..domain.requests_log import RequestRecord, format_request
from ..domain.plans import PreflightResult, ServerPlan
from ..services import elevation
from ..services.config_store import app_data_dir
from ..services.health import HealthResult, check_health, summarize
from ..services.network import primary_ipv4
from ..services.preflight import Preflight
from ..services.server_manager import LaunchError, ServerManager
from ..services.system import os_description
from .log_panel import APP, HTTP, JAR
from .workers import LineBridge

HEALTH_TIMEOUT = 90
STARTED_MARK = "Jersey app started"


class RunController(QObject):
    """Owns the ServerManager and drives the server panel."""

    def __init__(self, window, preflight: Preflight = None, sources_dir=None):
        super().__init__(window)
        self.window = window
        self.preflight = preflight or Preflight()
        self.bridge = LineBridge()
        self.bridge.line.connect(self._on_line)
        self.bridge.exited.connect(self._on_exit)
        self.bridge.request.connect(self._on_request)
        window.diagnostics_panel.retry_requested.connect(self.start)
        self.manager = ServerManager(sources_dir or app_data_dir() / "run",
                                     lambda i, l: self.bridge.line.emit(i, l),
                                     lambda i, c, r: self.bridge.exited.emit(i, c, r))
        self.plans: List[ServerPlan] = []
        self.health: dict = {}
        self.last_issues: List[Issue] = []
        self.access_urls: List[str] = []
        self._generation = 0
        self._failed = False

    # ----- state -------------------------------------------------------
    @property
    def running(self) -> bool:
        """True while a server process is alive."""
        return self.manager.any_running

    def server_count(self) -> int:
        """How many servers the last plan had (at least 1)."""
        return max(1, len(self.plans))

    def _set_state(self, state: str, pill: str = None) -> None:
        self.window.server_panel.set_state(state)
        self.window.set_status(state, pill)

    # ----- start -------------------------------------------------------
    def start(self) -> None:
        """Run the checks and, if all pass, start the servers."""
        if self.running:
            return
        self.window.hide_banner()
        self.window.diagnostics_panel.clear()
        self._set_state("checking", "Verificando…")
        config = deepcopy(self.window.config)
        self.window.bg.run(lambda: self.preflight.run(config), self._after_preflight, self._internal_error)

    def _after_preflight(self, result: PreflightResult) -> None:
        self.plans = result.plans or self.plans
        if not result.ok:
            self._set_state("stopped")
            self.show_issues("O servidor não iniciou", result.errors or result.issues, [])
            return
        self.plans = result.plans
        self._launch(result.plans)

    def _launch(self, plans: List[ServerPlan]) -> None:
        self._generation += 1
        self._failed = False
        self.health = {}
        log = self.window.log_panel
        log.append(f"===== Início: {time.strftime('%d/%m/%Y %H:%M:%S')} =====", APP)
        on_request = self.bridge.request.emit if self.window.config.log_requests else None
        try:
            self.manager.start(plans, self.window.config.xmx_mb, on_request)
        except LaunchError as exc:
            self._set_state("stopped")
            self.show_issues("O servidor não iniciou", [self._launch_issue(exc)], [])
            return
        for plan, command in zip(self.manager.plans, self.manager.commands):
            log.append(f"> [{plan.label}] {subprocess.list2cmdline(command)}", APP)
            log.append(f"  Pasta de trabalho: {plan.working_dir}", APP)
            if plan.backend_port:
                log.append(f"  Requisições no log: {plan.host}:{plan.port} → 127.0.0.1:{plan.backend_port}", APP)
        lan_ip = primary_ipv4()
        self.access_urls = [network_url(p.host, p.port, lan_ip) for p in plans]
        self.window.server_panel.set_urls([p.base_url for p in plans], self.access_urls)
        self.window.server_panel.set_health("Aguardando a API responder…")
        self._set_state("starting", "Iniciando…")
        for index, plan in enumerate(self.manager.plans):
            self._poll_health(index, plan, self._generation)

    def _on_request(self, index: int, record: RequestRecord) -> None:
        self.window.log_panel.append(self._prefix(index) + format_request(record), HTTP)

    @staticmethod
    def _launch_issue(exc: LaunchError) -> Issue:
        if exc.stage == "proxy":
            return Issue("ERR-03", f"Não foi possível abrir a porta {exc.plan.port}",
                         f"O Windows não deixou abrir {exc.plan.host}:{exc.plan.port} ({exc.cause}).",
                         "Usar a próxima porta livre.", fix=FixKind.CHANGE_PORT, evidence=str(exc.cause))
        java = exc.command[0] if exc.command else "java"
        return Issue("PRE-05", "Não foi possível executar o Java",
                     f"O Windows não executou {java} ({exc.cause}).",
                     "Instalar o Java 11 pelo winget.", fix=FixKind.INSTALL_JAVA, evidence=str(exc.cause))

    # ----- process events ---------------------------------------------
    def _prefix(self, index: int) -> str:
        return f"[{self.plans[index].port}] " if len(self.plans) > 1 and index < len(self.plans) else ""

    def _on_line(self, index: int, line: str) -> None:
        self.window.log_panel.append(self._prefix(index) + line, JAR)

    def _on_exit(self, index: int, code: int, requested: bool) -> None:
        self.window.log_panel.append(f"{self._prefix(index)}Processo encerrado (código {code}).", APP)
        if not requested and not self._failed:
            self._failed = True
            lines = self.manager.lines_of(index)
            issues = analyze_log(lines) or [unknown_failure(lines, code)]
            self.manager.stop_all()
            self._set_state("stopped", "Falhou")
            self.window.server_panel.set_health("O servidor parou com erro.", False)
            self.show_issues("O servidor parou com erro", issues, lines)
            return
        if not self.running:
            self._generation += 1
            self._set_state("stopped")
            if not self._failed:
                self.window.server_panel.set_health("Servidor parado.")

    # ----- stop ---------------------------------------------------------
    def stop(self) -> None:
        """Stop every server without blocking the window."""
        self._set_state("checking", "Parando…")
        self.window.bg.run(self.manager.stop_all, lambda _: self._after_stop())

    def _after_stop(self) -> None:
        if not self.running:
            self._generation += 1
            self._set_state("stopped")
            if not self._failed:
                self.window.server_panel.set_health("Servidor parado.")

    def stop_blocking(self) -> None:
        """Used when the window closes (SPEC RUN-05)."""
        self.manager.stop_all()

    # ----- health -------------------------------------------------------
    def _poll_health(self, index: int, plan: ServerPlan, generation: int) -> None:
        processes = self.manager.processes

        def poll() -> HealthResult:
            deadline = time.time() + HEALTH_TIMEOUT
            result = HealthResult(False, message="A API não respondeu no tempo limite (90 s).")
            while time.time() < deadline and generation == self._generation:
                if index < len(processes) and not processes[index].is_running:
                    return HealthResult(False, message="O processo terminou antes de responder.")
                result = check_health(plan.backend_url, timeout=2)
                if result.ok:
                    return result
                time.sleep(1)
            return result
        self.window.bg.run(poll, lambda r: self._health_result(index, r, generation))

    def _health_result(self, index: int, result: HealthResult, generation: int) -> None:
        if generation != self._generation:
            return
        self.health[index] = result
        self._show_health()

    def _show_health(self) -> None:
        summary = summarize([self.health[i] for i in sorted(self.health)], len(self.plans))
        self.window.server_panel.set_health(summary.text, summary.ok, " · ".join(summary.ids))
        if summary.ok:
            self._set_state("running", self._running_text())

    def _running_text(self) -> str:
        if not self.access_urls:
            return "Servidor em execução"
        more = f"  (+{len(self.access_urls) - 1} servidor{'es' if len(self.access_urls) > 2 else ''})" \
            if len(self.access_urls) > 1 else ""
        return f"Servidor em execução · {self.access_urls[0]}{more}"

    def copy_address(self) -> bool:
        """Copy the network address of the first server while it runs."""
        if not (self.running and self.access_urls):
            return False
        QGuiApplication.clipboard().setText(self.access_urls[0])
        return True

    def check_now(self) -> None:
        """Manual health check of every server (SPEC RUN-08)."""
        plans, generation = list(self.plans), self._generation
        self.window.server_panel.set_health("Testando…")
        self.window.bg.run(lambda: [check_health(p.base_url) for p in plans],
                           lambda results: self._manual_results(results, generation))

    def _manual_results(self, results: List[HealthResult], generation: int) -> None:
        if generation != self._generation:
            return
        self.health = dict(enumerate(results))
        self._show_health()

    def open_browser(self) -> None:
        """Open /sources of every server (SPEC RUN-07)."""
        for plan in self.plans:
            QDesktopServices.openUrl(QUrl(f"{plan.base_url}/sources"))

    # ----- diagnostics ---------------------------------------------------
    def show_issues(self, title: str, issues: List[Issue], lines: List[str]) -> None:
        """Show the problems in the 'Log e diagnóstico' tab and open it."""
        self.last_issues = list(issues)
        self.window.show_banner(title, issues)
        self.window.diagnostics_panel.show_issues(title, issues)
        self.window.show_diagnostics()

    def ai_prompt(self, issues: List[Issue], lines: List[str]) -> str:
        """Ready-to-paste question for an AI."""
        window = self.window
        java = window.java_best
        cases = [f"{c.id} | {c.path} | {window.case_version_text(c.path)}" for c in window.config.cases]
        context = DiagnosticContext(
            issues=issues, log_lines=lines or window.log_panel.lines(), os_info=os_description(),
            java_info=f"{java.describe()} ({java.path})" if java else window.java_text,
            jar_info=f"{window.config.jar_path} ({window.jar_versions_text})",
            command=" | ".join(subprocess.list2cmdline(c) for c in self.manager.commands),
            cases=cases, is_admin=elevation.is_admin())
        return build_ai_prompt(context)

    def copy_ai_prompt(self) -> None:
        """Copy the prompt about the current state (button in the server panel)."""
        QGuiApplication.clipboard().setText(self.ai_prompt(self.last_issues, []))
        QMessageBox.information(self.window, "Pergunta copiada",
                                "A pergunta completa foi copiada.\n\nAbra a sua IA (ChatGPT, Claude, Gemini…), "
                                "cole com Ctrl+V e envie.")

    def _internal_error(self, message: str) -> None:
        self._set_state("stopped")
        issue = Issue("INT-01", "Erro interno da ferramenta", message,
                      "Copiar a pergunta para uma IA ou reportar o erro.")
        self.show_issues("Erro inesperado", [issue], [])
