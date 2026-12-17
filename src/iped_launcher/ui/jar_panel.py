"""Step 2: where iped-webapi.jar is, and which Java will run it (SPEC JAR, JAVA)."""
from typing import List

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLineEdit,
    QRadioButton,
    QWidget,
)

from .widgets import Card, InfoBox, button, label, set_role


class JarPanel(Card):
    """Automatic search (C:\\iped, then all disks) or manual path."""

    mode_changed = Signal(bool)
    jar_selected = Signal(str)
    scan_requested = Signal()
    scan_cancel_requested = Signal()
    install_java_requested = Signal()

    def __init__(self, parent=None):
        super().__init__("Localização do IPED", step=2, parent=parent)
        self.auto_radio = QRadioButton("Localizar automaticamente")
        self.manual_radio = QRadioButton("Informar o caminho manualmente")
        group = QButtonGroup(self)
        group.addButton(self.auto_radio)
        group.addButton(self.manual_radio)
        self.auto_radio.setChecked(True)
        self.auto_radio.toggled.connect(self._mode_toggled)
        self.body.addWidget(self.auto_radio)
        self.body.addWidget(self.manual_radio)
        self.auto_box = self._build_auto()
        self.manual_box = self._build_manual()
        self.body.addWidget(self.auto_box)
        self.body.addWidget(self.manual_box)
        self.version_label = label("", "muted", wrap=True)
        self.java_label = label("Java: verificando…", "muted", wrap=True)
        self.install_button = button("Instalar Java 11", "outline")
        self.install_button.clicked.connect(self.install_java_requested.emit)
        self.install_button.hide()
        self.body.addWidget(self.version_label)
        java_row = QHBoxLayout()
        java_row.addWidget(self.java_label, 1)
        java_row.addWidget(self.install_button)
        self.body.addLayout(java_row)
        self.body.addStretch(1)
        self._show_mode(False)

    def _build_auto(self) -> QWidget:
        box = InfoBox()
        self.auto_status = label("Procurando em C:\\iped…", "muted", wrap=True)
        self.found_combo = QComboBox()
        self.found_combo.setToolTip("Todos os iped-webapi.jar encontrados. O primeiro é o recomendado.")
        self.found_combo.currentTextChanged.connect(self._found_changed)
        self.found_combo.hide()
        self.scan_progress = label("", "mono", wrap=True)
        self.scan_progress.hide()
        self.scan_button = button("Varrer todos os discos")
        self.scan_button.clicked.connect(self._scan_clicked)
        self._scanning = False
        box.layout_.addWidget(self.auto_status)
        box.layout_.addWidget(self.found_combo)
        box.layout_.addWidget(self.scan_progress)
        row = QHBoxLayout()
        row.addWidget(self.scan_button)
        row.addStretch(1)
        box.layout_.addLayout(row)
        return box

    def _build_manual(self) -> QWidget:
        box = QWidget()
        row = QHBoxLayout(box)
        row.setContentsMargins(0, 0, 0, 0)
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText(r"C:\iped\iped-4.x\lib\iped-webapi.jar")
        self.path_edit.editingFinished.connect(lambda: self.jar_selected.emit(self.path_edit.text().strip()))
        browse = button("Procurar…")
        browse.clicked.connect(self.browse)
        row.addWidget(self.path_edit, 1)
        row.addWidget(browse)
        return box

    def _mode_toggled(self, auto: bool) -> None:
        self._show_mode(not auto)
        self.mode_changed.emit(not auto)

    def _show_mode(self, manual: bool) -> None:
        self.auto_box.setVisible(not manual)
        self.manual_box.setVisible(manual)

    def set_manual(self, manual: bool, path: str = "") -> None:
        """Load the saved mode without emitting signals."""
        self.auto_radio.blockSignals(True)
        (self.manual_radio if manual else self.auto_radio).setChecked(True)
        self.auto_radio.blockSignals(False)
        self._show_mode(manual)
        if manual:
            self.path_edit.setText(path)

    def browse(self) -> bool:
        """Open the file dialog. Return True if a jar was chosen."""
        path, _ = QFileDialog.getOpenFileName(self, "Escolha o iped-webapi.jar", self.path_edit.text(),
                                              "iped-webapi.jar (iped-webapi.jar);;Arquivos jar (*.jar)")
        if not path:
            return False
        self.path_edit.setText(path)
        self.jar_selected.emit(path)
        return True

    def _scan_clicked(self) -> None:
        (self.scan_cancel_requested if self._scanning else self.scan_requested).emit()

    def _found_changed(self, path: str) -> None:
        if path and self.found_combo.isVisible():
            self.jar_selected.emit(path)

    def set_found(self, jars: List[str], where: str, current: str = "") -> None:
        """Show the search result in automatic mode."""
        self.found_combo.blockSignals(True)
        self.found_combo.clear()
        self.found_combo.addItems(jars)
        if current in jars:
            self.found_combo.setCurrentText(current)
        self.found_combo.blockSignals(False)
        self.found_combo.setVisible(bool(jars))
        if jars:
            self.auto_status.setText(f"✓ Encontrado em {where}")
            set_role(self.auto_status, "role", "ok")
        else:
            self.auto_status.setText(f"iped-webapi.jar não encontrado em {where}.")
            set_role(self.auto_status, "role", "bad")

    def set_scanning(self, scanning: bool) -> None:
        """Toggle the scan button between start and cancel."""
        self._scanning = scanning
        self.scan_button.setText("Cancelar varredura" if scanning else "Varrer todos os discos")
        self.scan_progress.setVisible(scanning)
        if scanning:
            self.auto_status.setText("Varrendo os discos… isso pode demorar alguns minutos.")
            set_role(self.auto_status, "role", "warn")

    def set_scan_progress(self, folder: str) -> None:
        """Show the folder being scanned."""
        self.scan_progress.setText(folder if len(folder) < 90 else "…" + folder[-88:])

    def set_versions(self, text: str) -> None:
        """Show IPED/Lucene versions of the selected jar."""
        self.version_label.setText(text)

    def set_java(self, text: str, ok: bool) -> None:
        """Show which Java will run the jar."""
        self.java_label.setText(("✓ " if ok else "✕ ") + text)
        set_role(self.java_label, "role", "ok" if ok else "bad")
        self.install_button.setVisible(not ok)
