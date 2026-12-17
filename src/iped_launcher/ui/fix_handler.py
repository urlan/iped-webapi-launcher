"""Applies the automatic fixes offered in the diagnostics dialog (SPEC FIX-03..06)."""
from typing import Callable, Dict

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QMessageBox

from ..domain import config_fixes
from ..domain.issues import FixKind, Issue
from ..services import elevation
from ..services.java_installer import ADOPTIUM_URL, InstallStatus, JavaInstaller, winget_command_text
from ..services.network import find_free_block
from ..services.system import total_ram_mb

Done = Callable[[bool, str], None]


class FixHandler:
    """Knows how to correct each FixKind, using the main window."""

    def __init__(self, window, installer: JavaInstaller = None):
        self.window = window
        self.installer = installer or JavaInstaller()
        self._handlers: Dict[FixKind, Callable[[Issue, Done], None]] = {
            FixKind.INSTALL_JAVA: self._install_java,
            FixKind.CHANGE_PORT: self._change_port,
            FixKind.USE_ANY_HOST: self._config_fix(config_fixes.use_any_host, "O IP agora é 0.0.0.0."),
            FixKind.RENAME_DUPLICATES: self._config_fix(config_fixes.rename_duplicates, "Nomes corrigidos."),
            FixKind.RESET_MEMORY: self._config_fix(config_fixes.reset_memory, "Memória automática."),
            FixKind.PER_VERSION_SERVERS: self._per_version,
            FixKind.INCREASE_MEMORY: self._increase_memory,
            FixKind.REMOVE_CASE: self._remove_case,
            FixKind.SELECT_JAR: self._select_jar,
            FixKind.SEARCH_JAR: self._search_jar,
            FixKind.RUN_AS_ADMIN: self._run_as_admin,
            FixKind.ADD_CASES: self._add_cases,
        }

    def apply(self, issue: Issue, done: Done) -> None:
        """Run the fix of the issue; done(ok, message) is called on the GUI thread."""
        handler = self._handlers.get(issue.fix)
        if handler is None:
            done(False, "Esta correção precisa ser feita manualmente.")
            return
        handler(issue, done)

    def _config_fix(self, transform, message: str):
        def handler(issue: Issue, done: Done) -> None:
            self.window.apply_config(transform(self.window.config))
            done(True, message)
        return handler

    def _per_version(self, issue: Issue, done: Done) -> None:
        if self.window.config.per_version_servers:
            done(False, "A opção “um servidor por versão” já está ativa. Um caso não informa a sua versão do "
                        "IPED: abra esse caso no IPED da versão correta ou remova o caso da lista.")
            return
        self.window.apply_config(config_fixes.enable_per_version(self.window.config))
        done(True, "Será iniciado um servidor por versão.")

    def _increase_memory(self, issue: Issue, done: Done) -> None:
        config = config_fixes.increase_memory(self.window.config, total_ram_mb())
        self.window.apply_config(config)
        done(True, f"Memória máxima do Java: {config.xmx_mb} MB.")

    def _remove_case(self, issue: Issue, done: Done) -> None:
        before = len(self.window.config.cases)
        config = config_fixes.remove_case(self.window.config, issue.target)
        if len(config.cases) == before:
            done(False, "Não encontrei o caso na lista. Remova o caso manualmente.")
            return
        self.window.apply_config(config)
        done(True, "Caso removido da lista.")

    def _change_port(self, issue: Issue, done: Done) -> None:
        config = self.window.config
        host, start = config.network.effective_host(), config.network.effective_port()
        count = self.window.run.server_count()

        def found(port):
            if port is None:
                done(False, "Nenhuma porta livre encontrada. Informe outra porta.")
                return
            self.window.apply_config(config_fixes.use_port(self.window.config, port))
            done(True, f"Porta alterada para {port}.")
        self.window.bg.run(lambda: find_free_block(host, start + 1, count), found,
                           lambda err: done(False, err))

    def _select_jar(self, issue: Issue, done: Done) -> None:
        self.window.jar_panel.set_manual(True, self.window.config.jar_path)
        self.window.on_jar_mode(True)
        chosen = self.window.jar_panel.browse()
        done(chosen, "Jar escolhido." if chosen else "")

    def _search_jar(self, issue: Issue, done: Done) -> None:
        self.window.jar_panel.set_manual(False)
        self.window.on_jar_mode(False)
        self.window.start_scan()
        done(True, "Varredura dos discos iniciada. Aguarde o resultado no passo 2.")

    def _add_cases(self, issue: Issue, done: Done) -> None:
        self.window.cases_panel.add_button.click()
        done(bool(self.window.config.cases), "")

    def _run_as_admin(self, issue: Issue, done: Done) -> None:
        if elevation.relaunch_as_admin():
            done(True, "A ferramenta foi aberta como administrador. Esta janela vai fechar.")
            self.window.close()
            return
        done(False, "A permissão de administrador foi negada.")

    def _install_java(self, issue: Issue, done: Done) -> None:
        if not self.installer.winget_path():
            self._no_winget(done)
            return
        if not self._confirm_install():
            done(False, "")
            return
        self.window.log_panel.append(f"> {winget_command_text()}")
        self.window.bg.run(self.installer.install, lambda r: self._installed(r, done),
                           lambda err: done(False, err))

    def _installed(self, result, done: Done) -> None:
        self.window.log_panel.append(result.message)
        if result.status is InstallStatus.SUCCESS:
            self.window.refresh_jar_info()
            done(True, "Java 11 instalado. Clique em “Tentar iniciar de novo”.")
            return
        done(False, result.message)

    def _confirm_install(self) -> bool:
        box = QMessageBox(self.window)
        box.setWindowTitle("Instalar o Java 11")
        box.setIcon(QMessageBox.Question)
        admin = elevation.is_admin()
        box.setText("A instalação do Java precisa de permissão de administrador." if not admin
                    else "A ferramenta vai instalar o Java 11.")
        box.setInformativeText(("O Windows vai mostrar uma janela de confirmação (UAC). Clique em “Sim”.\n\n"
                                if not admin else "") + f"Comando executado:\n{winget_command_text()}")
        ok = box.addButton("Permitir e instalar", QMessageBox.AcceptRole)
        box.addButton("Cancelar", QMessageBox.RejectRole)
        box.exec()
        return box.clickedButton() is ok

    def _no_winget(self, done: Done) -> None:
        box = QMessageBox(self.window)
        box.setWindowTitle("winget não encontrado")
        box.setIcon(QMessageBox.Warning)
        box.setText("O winget (Gerenciador de Pacotes do Windows) não está disponível nesta máquina.")
        box.setInformativeText("Baixe e instale o Java 11 (Temurin, arquivo .msi). Depois clique em "
                               "“Tentar iniciar de novo”.")
        open_btn = box.addButton("Abrir página de download", QMessageBox.AcceptRole)
        box.addButton("Fechar", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is open_btn:
            QDesktopServices.openUrl(QUrl(ADOPTIUM_URL))
        QApplication.processEvents()
        done(False, "Instale o Java 11 pela página do Temurin e tente de novo.")
