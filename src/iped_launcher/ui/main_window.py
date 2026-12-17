"""Main window: wires the panels to the configuration and the run controller."""
import os
import threading
import time
from dataclasses import replace
from pathlib import Path
from typing import Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QScrollArea,
    QSplitter,
    QTabWidget,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from ..domain.case_naming import is_valid_case_id, make_unique_id, slugify, suggest_case_id
from ..domain.command import iped_root_from_jar
from ..domain.issues import FixKind, Issue
from ..domain.java_version import JavaCandidate
from ..domain.models import AppConfig, CaseSource, NetworkProfile, normalize_path
from ..domain.versions import CaseRuntime
from ..services import elevation
from ..services.case_discovery import find_cases, is_case_folder, missing_parts
from ..services.config_store import ConfigStore
from ..services.jar_locator import DEFAULT_ROOTS, find_in_default, scan_drives
from ..services.java_locator import find_java
from ..services.version_reader import inspect_case, read_jar_versions
from .case_picker import ADD_ALL, CHOOSE, CasePickerDialog, ask_add_all
from .cases_panel import CasesPanel, CaseStatus
from .diagnostics_panel import DiagnosticsPanel
from .emblem import app_icon, emblem_pixmap
from .fix_handler import FixHandler
from .jar_panel import JarPanel
from .network_panel import NetworkPanel
from . import theme
from .log_panel import LogPanel
from .run_controller import RunController
from .server_panel import ServerPanel
from .widgets import ClickableLabel, button, label, set_role
from .workers import Background, LineBridge

PROGRESS_INTERVAL = 0.15
LOG_TAB = "Log e diagnóstico"
STATE_PILLS = {"stopped": ("Servidor parado", "pillOff"), "checking": ("Verificando…", "pillWait"),
               "starting": ("Iniciando…", "pillWait"), "running": ("Servidor em execução", "pillOn")}


def clean_path(path: str) -> str:
    """Absolute path with native separators and no trailing separator."""
    return os.path.normpath(os.path.abspath(path))


def case_status(path: str, runtime: CaseRuntime) -> CaseStatus:
    """Status shown in the cases table."""
    if not Path(path).is_dir():
        return CaseStatus(False, "Pasta não encontrada", "—")
    if not is_case_folder(path):
        return CaseStatus(False, "Falta " + ", ".join(missing_parts(path)), "—")
    return CaseStatus(True, "Caso válido", runtime.versions.label())


class MainWindow(QMainWindow):
    """IPED WebAPI control panel."""

    def __init__(self, store: ConfigStore = None, auto_locate: bool = True, run: RunController = None):
        super().__init__()
        self.setWindowTitle("IPED WebAPI — Painel de controle")
        self.setWindowIcon(app_icon())
        self.resize(1320, 900)
        self.setMinimumSize(980, 640)
        self.store = store or ConfigStore()
        self.config: AppConfig = self.store.load()
        self.bg = Background()
        self.statuses: Dict[str, CaseStatus] = {}
        self.java_best: Optional[JavaCandidate] = None
        self.java_text = "não verificado"
        self.jar_versions_text = "versão desconhecida"
        self._scan_cancel: Optional[threading.Event] = None
        self._progress = LineBridge()
        self._progress.progress.connect(lambda folder: self.jar_panel.set_scan_progress(folder))
        self._build()
        self.fixes = FixHandler(self)
        self.run = run or RunController(self)
        self._connect()
        self.apply_theme(self.config.theme)
        self._load_panels()
        if auto_locate:
            self._startup_checks()

    # ----- layout ---------------------------------------------------------
    def _build(self) -> None:
        self.cases_panel, self.jar_panel = CasesPanel(), JarPanel()
        self.network_panel, self.server_panel, self.log_panel = NetworkPanel(), ServerPanel(), LogPanel()
        self.diagnostics_panel = DiagnosticsPanel(lambda issue, done: self.fixes.apply(issue, done),
                                                  lambda: self.run.ai_prompt(self.run.last_issues, []))
        root = QWidget()
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._build_header())
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(False)
        self.tabs.addTab(self._scrolled(self._build_server_tab()), "Servidor IPED")
        self.log_tab = self._build_log_tab()
        self.tabs.addTab(self.log_tab, LOG_TAB)
        outer.addWidget(self.tabs, 1)
        self.setCentralWidget(root)

    @staticmethod
    def _scrolled(widget: QWidget) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(widget)
        return scroll

    def _build_header(self) -> QFrame:
        header = QFrame()
        header.setObjectName("header")
        row = QHBoxLayout(header)
        row.setContentsMargins(26, 14, 26, 14)
        logo = QLabel()
        logo.setPixmap(emblem_pixmap(44, self.devicePixelRatioF()))
        logo.setToolTip("IPED WebAPI")
        row.addWidget(logo)
        row.addSpacing(4)
        titles = QVBoxLayout()
        titles.setSpacing(0)
        titles.addWidget(label("IPED WebAPI", "title"))
        titles.addWidget(label("Painel de controle do servidor de pesquisa iped-webapi.jar", "muted"))
        row.addLayout(titles)
        row.addStretch(1)
        self.status_pill = ClickableLabel("Servidor parado")
        self.status_pill.setProperty("role", "pillOff")
        self.status_pill.clicked.connect(self._copy_address)
        row.addWidget(self.status_pill)
        row.addSpacing(8)
        self.theme_button = button("", tooltip="Alternar entre o modo escuro e o modo claro.")
        self.theme_button.clicked.connect(self.toggle_theme)
        row.addWidget(self.theme_button)
        self.admin_button = button("Reiniciar como administrador", tooltip="Abre a ferramenta com privilégio "
                                   "de administrador (o Windows pede confirmação).")
        self.admin_button.clicked.connect(self._restart_admin)
        self.admin_label = label("✓ Administrador", "ok")
        admin = elevation.is_admin()
        self.admin_button.setVisible(not admin)
        self.admin_label.setVisible(admin)
        row.addWidget(self.admin_button)
        row.addWidget(self.admin_label)
        return header

    def _build_banner(self) -> QFrame:
        self.banner = QFrame()
        self.banner.setObjectName("banner")
        row = QHBoxLayout(self.banner)
        row.setContentsMargins(18, 12, 18, 12)
        text = QVBoxLayout()
        self.banner_title = label("", "bannerTitle")
        self.banner_text = label("", wrap=True)
        text.addWidget(self.banner_title)
        text.addWidget(self.banner_text)
        row.addLayout(text, 1)
        see = button("Ver e corrigir", "danger")
        see.clicked.connect(self.show_diagnostics)
        row.addWidget(see)
        self.banner.hide()
        return self.banner

    def _build_server_tab(self) -> QWidget:
        content = QWidget()
        content.setObjectName("content")
        column = QVBoxLayout(content)
        column.setContentsMargins(24, 18, 24, 24)
        column.setSpacing(18)
        column.addWidget(self._build_banner())
        main = QHBoxLayout()
        main.setSpacing(18)
        left = QVBoxLayout()
        left.setSpacing(18)
        left.addWidget(self.cases_panel, 3)
        pair = QHBoxLayout()
        pair.setSpacing(18)
        pair.addWidget(self.jar_panel, 1)
        pair.addWidget(self.network_panel, 1)
        left.addLayout(pair, 2)
        right = QVBoxLayout()
        right.addWidget(self.server_panel)
        right.addStretch(1)
        main.addLayout(left, 65)
        main.addLayout(right, 35)
        column.addLayout(main, 1)
        return content

    def _build_log_tab(self) -> QWidget:
        content = QWidget()
        content.setObjectName("content")
        column = QVBoxLayout(content)
        column.setContentsMargins(24, 18, 24, 24)
        splitter = QSplitter(Qt.Vertical)
        splitter.setChildrenCollapsible(False)
        splitter.addWidget(self.diagnostics_panel)
        splitter.addWidget(self.log_panel)
        splitter.setStretchFactor(0, 2)
        splitter.setStretchFactor(1, 3)
        column.addWidget(splitter)
        return content

    def show_diagnostics(self) -> None:
        """Open the 'Log e diagnóstico' tab."""
        self.tabs.setCurrentWidget(self.log_tab)

    def _connect(self) -> None:
        cp, jp, np, sp = self.cases_panel, self.jar_panel, self.network_panel, self.server_panel
        cp.folder_chosen.connect(self.add_folder)
        cp.id_edited.connect(self._id_edited)
        cp.remove_requested.connect(self._remove_case)
        jp.mode_changed.connect(self.on_jar_mode)
        jp.jar_selected.connect(self._jar_selected)
        jp.scan_requested.connect(self.start_scan)
        jp.scan_cancel_requested.connect(self._cancel_scan)
        jp.install_java_requested.connect(self._install_java)
        np.settings_changed.connect(lambda s: self.apply_config(replace(self.config, network=s), refresh=False))
        np.profile_saved.connect(self._save_profile)
        np.profile_deleted.connect(self._delete_profile)
        np.profile_applied.connect(self._apply_profile)
        np.per_version_changed.connect(lambda v: self.apply_config(replace(self.config, per_version_servers=v),
                                                                   refresh=False))
        np.memory_changed.connect(lambda v: self.apply_config(replace(self.config, xmx_mb=v), refresh=False))
        np.log_requests_changed.connect(lambda v: self.apply_config(replace(self.config, log_requests=v),
                                                                    refresh=False))
        sp.start_requested.connect(self.run.start)
        sp.stop_requested.connect(self.run.stop)
        sp.open_requested.connect(self.run.open_browser)
        sp.health_requested.connect(self.run.check_now)
        sp.ai_requested.connect(self.run.copy_ai_prompt)

    def _load_panels(self) -> None:
        c = self.config
        self.network_panel.load(c.network, c.profiles, c.per_version_servers, c.xmx_mb, c.log_requests)
        self.jar_panel.set_manual(c.jar_manual, c.jar_path)
        self.refresh_cases()
        self.server_panel.set_urls([f"http://127.0.0.1:{c.network.effective_port()}"])

    # ----- configuration ----------------------------------------------------
    def apply_config(self, config: AppConfig, refresh: bool = True) -> None:
        """Replace the configuration, save it and refresh the panels."""
        jar_changed = config.jar_path != self.config.jar_path
        self.config = config
        self.store.save(config)
        if refresh:
            self.network_panel.load(config.network, config.profiles, config.per_version_servers, config.xmx_mb,
                                   config.log_requests)
            self.refresh_cases()
            self.inspect_cases()
        if jar_changed:
            self.refresh_jar_info()

    def refresh_cases(self) -> None:
        """Redraw the cases table."""
        self.cases_panel.set_cases(self.config.cases, self.statuses)

    def inspect_cases(self, paths: List[str] = None) -> None:
        """Compute validity and versions of cases in background."""
        paths = paths if paths is not None else [c.path for c in self.config.cases]
        todo = [p for p in paths if normalize_path(p) not in self.statuses]
        if not todo:
            return

        def work():
            return {normalize_path(p): case_status(p, inspect_case(p)) for p in todo}
        self.bg.run(work, self._statuses_ready)

    def _statuses_ready(self, statuses: Dict[str, CaseStatus]) -> None:
        self.statuses.update(statuses)
        self.refresh_cases()

    def case_version_text(self, path: str) -> str:
        """Version label of a case for the AI prompt."""
        status = self.statuses.get(normalize_path(path))
        return status.version if status else "não verificada"

    # ----- cases ---------------------------------------------------------------
    def add_folder(self, folder: str) -> None:
        """Add a case folder or ask which cases of a parent folder to add."""
        self.cases_panel.add_button.setEnabled(False)
        self.cases_panel.add_button.setText("Procurando casos…")

        def work():
            found = find_cases(folder)
            return found, {normalize_path(str(p)): inspect_case(str(p)).versions.label() for p in found}
        self.bg.run(work, lambda r: self._cases_found(clean_path(folder), *r), self._add_failed)

    def _reset_add_button(self) -> None:
        self.cases_panel.add_button.setEnabled(True)
        self.cases_panel.add_button.setText("+  Adicionar pasta")

    def _add_failed(self, message: str) -> None:
        self._reset_add_button()
        QMessageBox.warning(self, "Erro ao ler a pasta", message)

    def _cases_found(self, folder: str, found: List[Path], versions: Dict[str, str]) -> None:
        self._reset_add_button()
        if not found:
            QMessageBox.information(self, "Nenhum caso encontrado",
                                    f"Não encontrei caso do IPED em:\n{folder}\n\nUm caso é a pasta que contém a "
                                    "subpasta “iped” com as pastas index, lib e data.")
            return
        if len(found) == 1 and normalize_path(str(found[0])) == normalize_path(folder):
            self.add_case_paths([str(found[0])])
            return
        self._ask_which(folder, found, versions)

    def _ask_which(self, folder: str, found: List[Path], versions: Dict[str, str]) -> None:
        already = {normalize_path(c.path) for c in self.config.cases}
        new = [p for p in found if normalize_path(str(p)) not in already]
        if not new:
            QMessageBox.information(self, "Casos já adicionados", "Todos os casos desta pasta já estão na lista.")
            return
        answer = ask_add_all(self, folder, len(new))
        if answer == ADD_ALL:
            self.add_case_paths([str(p) for p in new])
        elif answer == CHOOSE:
            dialog = CasePickerDialog(folder, found, already, versions, self)
            if dialog.exec():
                self.add_case_paths(dialog.selected())

    def add_case_paths(self, paths: List[str]) -> None:
        """Append cases with suggested unique ids."""
        cases = list(self.config.cases)
        ids = {c.id for c in cases}
        for path in map(clean_path, paths):
            if any(normalize_path(c.path) == normalize_path(path) for c in cases):
                continue
            case = CaseSource(suggest_case_id(path, ids), path)
            ids.add(case.id)
            cases.append(case)
        self.apply_config(replace(self.config, cases=cases))

    def _id_edited(self, row: int, new_id: str) -> None:
        cases = list(self.config.cases)
        if not 0 <= row < len(cases) or cases[row].id == new_id:
            return
        others = {c.id for i, c in enumerate(cases) if i != row}
        problem = self._id_problem(new_id, others)
        if problem:
            new_id = self._ask_suggestion(problem, make_unique_id(slugify(new_id), others))
            if not new_id:
                self.refresh_cases()
                return
        cases[row] = replace(cases[row], id=new_id)
        self.apply_config(replace(self.config, cases=cases))

    @staticmethod
    def _id_problem(new_id: str, others: set) -> str:
        if not is_valid_case_id(new_id):
            return (f"“{new_id}” não é um nome válido. Use só letras minúsculas sem acento, números, "
                    "'.', '-' e '_'.")
        if new_id in others:
            return f"Já existe um caso com o nome “{new_id}”."
        return ""

    def _ask_suggestion(self, problem: str, suggestion: str) -> str:
        """Offer the suggested name. Return it if accepted, else empty string."""
        answer = QMessageBox.question(self, "Nome inválido", f"{problem}\n\nUsar a sugestão “{suggestion}”?",
                                      QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
        return suggestion if answer == QMessageBox.Yes else ""

    def _remove_case(self, row: int) -> None:
        cases = list(self.config.cases)
        if not 0 <= row < len(cases):
            return
        answer = QMessageBox.question(self, "Remover caso", f"Remover o caso “{cases[row].id}” da lista?\n\n"
                                      "A pasta do caso não é apagada.")
        if answer == QMessageBox.Yes:
            del cases[row]
            self.apply_config(replace(self.config, cases=cases))

    # ----- jar and java ---------------------------------------------------------
    def _startup_checks(self) -> None:
        self.inspect_cases()
        if self.config.jar_manual or (self.config.jar_path and Path(self.config.jar_path).is_file()):
            where = "configuração salva"
            if not self.config.jar_manual:
                self.jar_panel.set_found([self.config.jar_path], where, self.config.jar_path)
            self.refresh_jar_info()
            return
        self.locate_default()

    def locate_default(self) -> None:
        """Search C:\\iped; if nothing is found, scan the disks (SPEC JAR-01, JAR-02)."""
        self.bg.run(find_in_default, self._default_found)

    def _default_found(self, jars: List[str]) -> None:
        where = " / ".join(DEFAULT_ROOTS[:1]) or "pastas padrão"
        if jars:
            self.jar_panel.set_found(jars, where, jars[0])
            self._jar_selected(jars[0])
            return
        self.jar_panel.set_found([], where)
        self.start_scan()

    def start_scan(self) -> None:
        """Scan every local drive in background (cancellable)."""
        if self._scan_cancel is not None:
            return
        cancel = threading.Event()
        self._scan_cancel = cancel
        self.jar_panel.set_scanning(True)
        last = [0.0]

        def on_folder(folder: str) -> None:
            if time.time() - last[0] > PROGRESS_INTERVAL:
                last[0] = time.time()
                self._progress.progress.emit(folder)
        self.bg.run(lambda: scan_drives(cancel, on_folder), lambda jars: self._scan_done(jars, cancel))

    def _cancel_scan(self) -> None:
        if self._scan_cancel is not None:
            self._scan_cancel.set()

    def _scan_done(self, jars: List[str], cancel: threading.Event) -> None:
        self._scan_cancel = None
        self.jar_panel.set_scanning(False)
        where = "todos os discos" + (" (varredura cancelada)" if cancel.is_set() else "")
        self.jar_panel.set_found(jars, where, jars[0] if jars else "")
        if jars:
            self._jar_selected(jars[0])
        elif not cancel.is_set():
            QMessageBox.information(self, "Jar não encontrado",
                                    "Não encontrei o iped-webapi.jar nos discos. Marque “Informar o caminho "
                                    "manualmente” e escolha o arquivo.")

    def on_jar_mode(self, manual: bool) -> None:
        """Automatic or manual jar location (SPEC JAR-03)."""
        self.apply_config(replace(self.config, jar_manual=manual), refresh=False)
        if not manual and not self.jar_panel.found_combo.count():
            self.locate_default()

    def _jar_selected(self, path: str) -> None:
        path = clean_path(path) if path else ""
        if path and path != self.config.jar_path:
            self.apply_config(replace(self.config, jar_path=path), refresh=False)

    def refresh_jar_info(self) -> None:
        """Read versions of the jar and find the Java that will run it."""
        jar = self.config.jar_path
        if not jar or not Path(jar).is_file():
            self.jar_panel.set_versions("Escolha um iped-webapi.jar válido.")
            jar = ""
        self.jar_panel.set_java("Java: verificando…", True)

        def work():
            versions = read_jar_versions(Path(jar)) if jar else None
            best, probed = find_java(iped_root_from_jar(Path(jar)) if jar else None)
            return versions, best, probed
        self.bg.run(work, self._jar_info_ready)

    def _jar_info_ready(self, result) -> None:
        versions, best, probed = result
        if versions is not None:
            self.jar_versions_text = versions.label()
            self.jar_panel.set_versions(f"Versão do jar: {versions.label()}")
        self.java_best = best
        if best:
            self.java_text = best.describe()
            self.jar_panel.set_java(self.java_text, True)
            return
        old = [c for c in probed if c.major]
        self.java_text = (f"Java {old[0].version_text or old[0].major} é antigo (precisa do 11 ou superior)"
                          if old else "Java 11 não encontrado")
        self.jar_panel.set_java(self.java_text, False)

    def _install_java(self) -> None:
        issue = Issue("PRE-05", "Java", "", "", fix=FixKind.INSTALL_JAVA)
        self.fixes.apply(issue, lambda ok, msg: msg and self.log_panel.append(msg))

    # ----- profiles ----------------------------------------------------------------
    def _save_profile(self, name: str) -> None:
        settings = self.network_panel.current()
        profile = NetworkProfile(name, settings.effective_host(), settings.effective_port())
        profiles = [p for p in self.config.profiles if p.name != name] + [profile]
        self.apply_config(replace(self.config, profiles=profiles, network=settings))

    def _delete_profile(self, name: str) -> None:
        profiles = [p for p in self.config.profiles if p.name != name]
        self.apply_config(replace(self.config, profiles=profiles))

    def _apply_profile(self, name: str) -> None:
        profile = self.config.find_profile(name)
        if profile:
            self.apply_config(self.config.with_network(auto=False, host=profile.host, port=profile.port))

    # ----- theme ---------------------------------------------------------------------
    def apply_theme(self, name: str) -> None:
        """Apply the dark or light style to the whole application."""
        theme.set_current(name)
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(theme.build_style(theme.current()))
        light = name == theme.LIGHT_NAME
        self.theme_button.setText("☾  Modo escuro" if light else "☀  Modo claro")
        self.refresh_cases()

    def toggle_theme(self) -> None:
        """Switch between dark and light and save the choice."""
        name = theme.DARK_NAME if self.config.theme == theme.LIGHT_NAME else theme.LIGHT_NAME
        self.apply_config(replace(self.config, theme=name), refresh=False)
        self.apply_theme(name)

    # ----- status, banner, admin ------------------------------------------------------
    def set_status(self, state: str, text: str = None) -> None:
        """Update the pill in the header."""
        default_text, role = STATE_PILLS[state]
        if text == "Falhou":
            role = "pillBad"
        self.status_pill.setText(text or default_text)
        set_role(self.status_pill, "role", role)
        running = state == "running"
        self.status_pill.setCursor(Qt.PointingHandCursor if running else Qt.ArrowCursor)
        self.status_pill.setToolTip("Clique para copiar o endereço." if running else "")

    def _copy_address(self) -> None:
        if self.run.copy_address():
            self.status_pill.setToolTip(f"Copiado: {self.run.access_urls[0]}")
            QToolTip.showText(QCursor.pos(), f"Endereço copiado: {self.run.access_urls[0]}", self.status_pill)

    def show_banner(self, title: str, issues: List[Issue]) -> None:
        """Red bar above the panels with a summary of the problems."""
        self.banner_title.setText(title)
        first = issues[0].title if issues else ""
        more = f" (+{len(issues) - 1})" if len(issues) > 1 else ""
        self.banner_text.setText(f"{first}{more}")
        self.banner.setVisible(bool(issues))
        index = self.tabs.indexOf(self.log_tab)
        self.tabs.setTabText(index, f"{LOG_TAB} ({len(issues)})" if issues else LOG_TAB)

    def hide_banner(self) -> None:
        """Hide the problem bar."""
        self.banner.hide()
        self.tabs.setTabText(self.tabs.indexOf(self.log_tab), LOG_TAB)

    def _restart_admin(self) -> None:
        if self.run.running and QMessageBox.question(
                self, "Reiniciar", "O servidor será parado. Continuar?") != QMessageBox.Yes:
            return
        if elevation.relaunch_as_admin():
            self.close()
        else:
            QMessageBox.warning(self, "Administrador", "A permissão de administrador foi negada.")

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt API)
        """Stop servers and scans before closing (SPEC RUN-05)."""
        self._cancel_scan()
        self.run.stop_blocking()
        self.store.save(self.config)
        super().closeEvent(event)
