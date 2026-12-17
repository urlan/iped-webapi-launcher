"""Step 1: list of indexed cases (SPEC CAS-01..09)."""
from dataclasses import dataclass
from typing import Dict, List

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHeaderView,
    QTableWidget,
    QTableWidgetItem,
)

from ..domain.models import CaseSource, normalize_path
from . import theme
from .widgets import Card, button, label

COL_ID, COL_PATH, COL_VERSION, COL_STATE, COL_REMOVE = range(5)


@dataclass(frozen=True)
class CaseStatus:
    """What the panel shows about one case folder."""

    valid: bool
    state: str
    version: str


class CasesPanel(Card):
    """Table of cases with add, rename and remove."""

    folder_chosen = Signal(str)
    id_edited = Signal(int, str)
    remove_requested = Signal(int)

    def __init__(self, parent=None):
        super().__init__("Casos indexados", step=1, parent=parent)
        self.count_label = label("", "muted")
        self.header.insertWidget(2, self.count_label)
        self.add_button = button("+  Adicionar pasta", "outline",
                                 "Escolha a pasta de um caso ou a pasta que contém vários casos.")
        self.add_button.clicked.connect(self._choose_folder)
        self.header.addWidget(self.add_button)
        self.body.addWidget(label("O nome do caso vem do nome da pasta. Dê dois cliques no nome para editar. "
                                  "Se a pasta contém vários casos, a ferramenta pergunta quais adicionar.",
                                  "muted", wrap=True))
        self.table = self._make_table()
        self.body.addWidget(self.table)
        self._loading = False
        self._cases: List[CaseSource] = []

    def _make_table(self) -> QTableWidget:
        table = QTableWidget(0, 5)
        table.setHorizontalHeaderLabels(["Nome (id)", "Pasta", "Versão", "Estado", ""])
        table.verticalHeader().setVisible(False)
        table.setSelectionMode(QAbstractItemView.NoSelection)
        table.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed)
        table.setShowGrid(False)
        table.setMinimumHeight(190)
        header = table.horizontalHeader()
        header.setSectionResizeMode(COL_ID, QHeaderView.Interactive)
        header.setSectionResizeMode(COL_PATH, QHeaderView.Stretch)
        header.setSectionResizeMode(COL_VERSION, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(COL_STATE, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(COL_REMOVE, QHeaderView.Fixed)
        table.setColumnWidth(COL_ID, 190)
        table.setColumnWidth(COL_REMOVE, 90)
        table.itemChanged.connect(self._item_changed)
        table.cellClicked.connect(self._cell_clicked)
        table.setMouseTracking(True)
        return table

    def _cell_clicked(self, row: int, column: int) -> None:
        if column == COL_REMOVE and 0 <= row < len(self._cases):
            self.remove_requested.emit(row)

    def _choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Escolha a pasta do caso (ou a pasta com vários casos)")
        if folder:
            self.folder_chosen.emit(folder)

    def set_cases(self, cases: List[CaseSource], statuses: Dict[str, CaseStatus]) -> None:
        """Redraw the table."""
        self._loading = True
        self._cases = list(cases)
        self.table.clearContents()
        self.table.setRowCount(len(cases))
        for row, case in enumerate(cases):
            self._fill_row(row, case, statuses.get(normalize_path(case.path)))
        self.table.resizeRowsToContents()
        n = len(cases)
        self.count_label.setText("1 caso" if n == 1 else f"{n} casos")
        self._loading = False

    def _fill_row(self, row: int, case: CaseSource, status: CaseStatus) -> None:
        id_item = QTableWidgetItem(case.id)
        id_item.setToolTip("Dois cliques para editar o nome usado na API.")
        self.table.setItem(row, COL_ID, id_item)
        self.table.setItem(row, COL_PATH, self._readonly(case.path, case.path))
        version = status.version if status else "…"
        self.table.setItem(row, COL_VERSION, self._readonly(version))
        state, color = self._state_text(status)
        state_item = self._readonly(state)
        state_item.setForeground(QColor(color))
        self.table.setItem(row, COL_STATE, state_item)
        remove = self._readonly("Remover", "Remover este caso da lista (a pasta não é apagada).")
        remove.setForeground(QColor(theme.current().muted))
        remove.setTextAlignment(Qt.AlignCenter)
        self.table.setItem(row, COL_REMOVE, remove)

    @staticmethod
    def _state_text(status: CaseStatus):
        p = theme.current()
        if status is None:
            return "Verificando…", p.muted
        return (f"✓ {status.state}", p.ok) if status.valid else (f"✕ {status.state}", p.bad)

    @staticmethod
    def _readonly(text: str, tooltip: str = "") -> QTableWidgetItem:
        item = QTableWidgetItem(text)
        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
        if tooltip:
            item.setToolTip(tooltip)
        return item

    def _item_changed(self, item: QTableWidgetItem) -> None:
        if self._loading or item.column() != COL_ID:
            return
        self.id_edited.emit(item.row(), item.text().strip())
