"""Unified live log with filters: launcher, IPED server output and HTTP requests."""
from typing import List, Tuple

from PySide6.QtGui import QFont, QGuiApplication, QTextCursor
from PySide6.QtWidgets import QCheckBox, QFrame, QHBoxLayout, QPlainTextEdit, QVBoxLayout

from .widgets import button, label

MAX_ENTRIES = 20000
APP, JAR, HTTP = "app", "jar", "http"
FILTERS = [(JAR, "Servidor IPED"), (HTTP, "Requisições HTTP")]


class LogPanel(QFrame):
    """Dark console that keeps every line and shows the categories selected."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self._entries: List[Tuple[str, str]] = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addLayout(self._build_top())
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setMaximumBlockCount(MAX_ENTRIES)
        self.text.setMinimumHeight(220)
        self.text.setPlaceholderText("Aguardando início do servidor…")
        self.text.setFont(QFont("Consolas", 9))
        layout.addWidget(self.text, 1)

    def _build_top(self) -> QHBoxLayout:
        top = QHBoxLayout()
        top.setContentsMargins(16, 10, 10, 10)
        top.addWidget(label("Log ao vivo", "h2"))
        top.addSpacing(16)
        self.checks = {}
        for category, text in FILTERS:
            check = QCheckBox(text)
            check.setChecked(True)
            check.toggled.connect(self._rebuild)
            self.checks[category] = check
            top.addWidget(check)
            top.addSpacing(14)
        top.addStretch(1)
        copy = button("Copiar log", "ghost")
        copy.clicked.connect(lambda: QGuiApplication.clipboard().setText(self.text.toPlainText()))
        clear = button("Limpar", "ghost")
        clear.clicked.connect(self.clear)
        top.addWidget(copy)
        top.addWidget(clear)
        return top

    def _visible(self, category: str) -> bool:
        check = self.checks.get(category)
        return check is None or check.isChecked()

    def append(self, line: str, category: str = APP) -> None:
        """Keep the line and show it if its category is selected."""
        self._entries.append((category, line))
        del self._entries[:-MAX_ENTRIES]
        if self._visible(category):
            self.text.appendPlainText(line)

    def _rebuild(self, *_):
        self.text.setPlainText("\n".join(line for cat, line in self._entries if self._visible(cat)))
        self.text.moveCursor(QTextCursor.MoveOperation.End)

    def clear(self) -> None:
        """Remove every line."""
        self._entries.clear()
        self.text.clear()

    def lines(self) -> List[str]:
        """Every line kept, whatever the filters (used in the AI prompt)."""
        return [line for _, line in self._entries]
