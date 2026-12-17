"""Step 3: network settings, saved profiles and advanced options (SPEC NET, review item 2)."""
from typing import List

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLineEdit,
    QRadioButton,
)
from PySide6.QtGui import QIntValidator

from ..domain.models import DEFAULT_HOST, DEFAULT_PORT, NetworkProfile, NetworkSettings
from .widgets import Card, button, label

NO_PROFILE = "— Configurações salvas —"


class NetworkPanel(Card):
    """Automatic (0.0.0.0:8080) or manual IP/port, plus named profiles."""

    settings_changed = Signal(object)
    profile_saved = Signal(str)
    profile_deleted = Signal(str)
    profile_applied = Signal(str)
    per_version_changed = Signal(bool)
    memory_changed = Signal(int)
    log_requests_changed = Signal(bool)

    def __init__(self, parent=None):
        super().__init__("Rede do servidor", step=3, parent=parent)
        self.auto_radio = QRadioButton(f"Automático ({DEFAULT_HOST}, porta {DEFAULT_PORT})")
        self.manual_radio = QRadioButton("Definir IP e porta")
        group = QButtonGroup(self)
        group.addButton(self.auto_radio)
        group.addButton(self.manual_radio)
        self.auto_radio.setChecked(True)
        self.body.addWidget(self.auto_radio)
        self.body.addWidget(self.manual_radio)
        self.body.addLayout(self._build_fields())
        self.body.addWidget(label("0.0.0.0 aceita conexões de qualquer computador da rede. "
                                  "127.0.0.1 aceita somente desta máquina.", "muted", wrap=True))
        self.body.addLayout(self._build_profiles())
        self.body.addWidget(label("AVANÇADO", "caps"))
        self.body.addLayout(self._build_advanced())
        self.body.addStretch(1)
        self.auto_radio.toggled.connect(self._emit)
        self._update_enabled()

    def _build_fields(self) -> QGridLayout:
        grid = QGridLayout()
        grid.addWidget(label("IP", "muted"), 0, 0)
        grid.addWidget(label("Porta", "muted"), 0, 1)
        self.host_edit = QLineEdit(DEFAULT_HOST)
        self.port_spin = QLineEdit(str(DEFAULT_PORT))
        self.port_spin.setValidator(QIntValidator(1, 65535, self))
        self.port_spin.setMaximumWidth(120)
        self.host_edit.editingFinished.connect(self._emit)
        self.port_spin.editingFinished.connect(self._emit)
        grid.addWidget(self.host_edit, 1, 0)
        grid.addWidget(self.port_spin, 1, 1)
        grid.setColumnStretch(0, 1)
        return grid

    def _build_profiles(self) -> QHBoxLayout:
        row = QHBoxLayout()
        self.profile_combo = QComboBox()
        self.profile_combo.setToolTip("Escolha uma configuração salva para aplicar o IP e a porta.")
        self.profile_combo.activated.connect(self._profile_activated)
        save = button("Salvar", tooltip="Salvar o IP e a porta atuais com um nome.")
        save.clicked.connect(self._save_profile)
        self.delete_button = button("Excluir", "ghost", "Excluir a configuração selecionada.")
        self.delete_button.clicked.connect(self._delete_profile)
        row.addWidget(self.profile_combo, 1)
        row.addWidget(save)
        row.addWidget(self.delete_button)
        return row

    def _build_advanced(self) -> QGridLayout:
        grid = QGridLayout()
        self.per_version_check = QCheckBox("Um servidor por versão do IPED (portas seguidas)")
        self.per_version_check.setToolTip("Use quando os casos foram processados por versões diferentes do IPED/Lucene.")
        self.per_version_check.toggled.connect(self.per_version_changed.emit)
        self.memory_spin = QLineEdit()
        self.memory_spin.setValidator(QIntValidator(0, 262144, self))
        self.memory_spin.setPlaceholderText("Automática")
        self.memory_spin.setMaximumWidth(120)
        self.memory_spin.setToolTip("Em MB. Vazio = o Java escolhe. Exemplo: 8192 para 8 GB.")
        self.memory_spin.editingFinished.connect(lambda: self.memory_changed.emit(self.memory_mb()))
        self.log_requests_check = QCheckBox("Mostrar requisições no log (pesquisas, downloads…)")
        self.log_requests_check.setToolTip("A ferramenta recebe cada requisição, registra no log e repassa ao "
                                           "iped-webapi.jar. Vale a partir do próximo início do servidor.")
        self.log_requests_check.toggled.connect(self.log_requests_changed.emit)
        grid.addWidget(self.per_version_check, 0, 0, 1, 2)
        grid.addWidget(self.log_requests_check, 1, 0, 1, 2)
        grid.addWidget(label("Memória máxima do Java (MB)", "muted"), 2, 0)
        grid.addWidget(self.memory_spin, 2, 1)
        grid.setColumnStretch(0, 1)
        return grid

    def _update_enabled(self) -> None:
        manual = self.manual_radio.isChecked()
        self.host_edit.setEnabled(manual)
        self.port_spin.setEnabled(manual)

    @staticmethod
    def _int(text: str) -> int:
        return int(text) if text.strip().isdigit() else 0

    def memory_mb(self) -> int:
        """Memory typed by the user (0 = automatic)."""
        return self._int(self.memory_spin.text())

    def current(self) -> NetworkSettings:
        """Settings shown in the panel (port 0 = invalid, reported by the preflight)."""
        return NetworkSettings(self.auto_radio.isChecked(), self.host_edit.text().strip(),
                               self._int(self.port_spin.text()))

    def _emit(self, *_):
        self._update_enabled()
        self.settings_changed.emit(self.current())

    def load(self, settings: NetworkSettings, profiles: List[NetworkProfile], per_version: bool, xmx: int,
             log_requests: bool = True) -> None:
        """Show saved values without emitting change signals."""
        widgets = (self.auto_radio, self.host_edit, self.port_spin, self.per_version_check, self.memory_spin,
                   self.log_requests_check)
        for widget in widgets:
            widget.blockSignals(True)
        (self.auto_radio if settings.auto else self.manual_radio).setChecked(True)
        self.host_edit.setText(settings.host)
        self.port_spin.setText(str(settings.port))
        self.per_version_check.setChecked(per_version)
        self.memory_spin.setText(str(xmx) if xmx else "")
        self.log_requests_check.setChecked(log_requests)
        for widget in widgets:
            widget.blockSignals(False)
        self._update_enabled()
        self.set_profiles(profiles)

    def set_profiles(self, profiles: List[NetworkProfile]) -> None:
        """Refresh the saved configurations list."""
        self.profile_combo.clear()
        self.profile_combo.addItem(NO_PROFILE)
        for profile in profiles:
            self.profile_combo.addItem(f"{profile.name}  ({profile.host}:{profile.port})", profile.name)
        self.delete_button.setEnabled(bool(profiles))

    def _profile_activated(self, index: int) -> None:
        name = self.profile_combo.itemData(index)
        if name:
            self.profile_applied.emit(name)

    def _save_profile(self) -> None:
        settings = self.current()
        suggestion = f"{settings.effective_host()}:{settings.effective_port()}"
        name, ok = QInputDialog.getText(self, "Salvar configuração", "Nome da configuração:", text=suggestion)
        if ok and name.strip():
            self.profile_saved.emit(name.strip())

    def _delete_profile(self) -> None:
        name = self.profile_combo.currentData()
        if name:
            self.profile_deleted.emit(name)
