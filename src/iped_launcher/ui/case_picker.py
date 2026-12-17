"""Ask which cases to add when a folder contains several cases (item 4 of the review)."""
from pathlib import Path
from typing import Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from ..domain.models import normalize_path
from .widgets import button, label

ADD_ALL, CHOOSE, CANCEL = range(3)


def ask_add_all(parent: QWidget, root: str, count: int) -> int:
    """First question: add every case found, choose some, or cancel."""
    box = QMessageBox(parent)
    box.setWindowTitle("Vários casos encontrados")
    box.setIcon(QMessageBox.Question)
    box.setText(f"Encontrei {count} casos do IPED dentro de:\n{root}")
    box.setInformativeText("Você quer adicionar todos os casos?")
    all_btn = box.addButton("Adicionar todos", QMessageBox.AcceptRole)
    choose_btn = box.addButton("Escolher quais", QMessageBox.ActionRole)
    box.addButton("Cancelar", QMessageBox.RejectRole)
    box.setDefaultButton(all_btn)
    box.exec()
    clicked = box.clickedButton()
    return ADD_ALL if clicked is all_btn else CHOOSE if clicked is choose_btn else CANCEL


class CasePickerDialog(QDialog):
    """Checklist of the cases found under a folder."""

    def __init__(self, root: str, found: List[Path], already: set, versions: Dict[str, str],
                 parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowTitle("Escolha os casos")
        self.resize(720, 480)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.addWidget(label("Escolha os casos para adicionar", "h2"))
        layout.addWidget(label(f"Pasta: {root}", "muted", wrap=True))
        self.list = QListWidget()
        for path in found:
            self._add_item(path, normalize_path(str(path)) in already, versions.get(normalize_path(str(path)), ""))
        layout.addWidget(self.list, 1)
        layout.addLayout(self._buttons())
        self.list.itemChanged.connect(self._refresh_ok)
        self._refresh_ok()

    def _add_item(self, path: Path, exists: bool, version: str) -> None:
        suffix = "  —  já está na lista" if exists else (f"  —  {version}" if version else "")
        item = QListWidgetItem(f"{path.name}\n{path}{suffix}")
        item.setData(Qt.UserRole, str(path))
        flags = Qt.ItemIsUserCheckable | (Qt.ItemIsEnabled if not exists else Qt.NoItemFlags)
        item.setFlags(flags)
        item.setCheckState(Qt.Unchecked)
        self.list.addItem(item)

    def _buttons(self) -> QHBoxLayout:
        row = QHBoxLayout()
        mark = button("Marcar todos", "ghost")
        mark.clicked.connect(lambda: self._set_all(Qt.Checked))
        unmark = button("Desmarcar todos", "ghost")
        unmark.clicked.connect(lambda: self._set_all(Qt.Unchecked))
        row.addWidget(mark)
        row.addWidget(unmark)
        row.addStretch(1)
        cancel = button("Cancelar")
        cancel.clicked.connect(self.reject)
        self.ok = button("Adicionar selecionados", "primary")
        self.ok.clicked.connect(self.accept)
        row.addWidget(cancel)
        row.addWidget(self.ok)
        return row

    def _items(self):
        return [self.list.item(i) for i in range(self.list.count())]

    def _set_all(self, state) -> None:
        for item in self._items():
            if item.flags() & Qt.ItemIsEnabled:
                item.setCheckState(state)

    def _refresh_ok(self, *_):
        n = len(self.selected())
        self.ok.setEnabled(n > 0)
        self.ok.setText(f"Adicionar {n} selecionado" + ("s" if n != 1 else "") if n else "Adicionar selecionados")

    def selected(self) -> List[str]:
        """Paths the user checked."""
        return [i.data(Qt.UserRole) for i in self._items() if i.checkState() == Qt.Checked]
