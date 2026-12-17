"""Small reusable widgets and helpers."""
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget


def set_role(widget: QWidget, prop: str, value: str) -> None:
    """Change a style property and refresh the style."""
    widget.setProperty(prop, value)
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def label(text: str = "", role: Optional[str] = None, wrap: bool = False, selectable: bool = False) -> QLabel:
    """Create a styled label."""
    widget = QLabel(text)
    if role:
        widget.setProperty("role", role)
    widget.setWordWrap(wrap)
    if selectable:
        widget.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return widget


def button(text: str, kind: Optional[str] = None, tooltip: str = "") -> QPushButton:
    """Create a styled button."""
    widget = QPushButton(text)
    if kind:
        widget.setProperty("kind", kind)
    widget.setCursor(Qt.PointingHandCursor)
    if tooltip:
        widget.setToolTip(tooltip)
    return widget


class ClickableLabel(QLabel):
    """Label that emits clicked (used by the status pill to copy the address)."""

    clicked = Signal()

    def mousePressEvent(self, event) -> None:  # noqa: N802 (Qt API)
        """Emit clicked on left click."""
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class Card(QFrame):
    """Rounded panel with an optional step number and a title."""

    def __init__(self, title: str, step: Optional[int] = None, parent: QWidget = None):
        super().__init__(parent)
        self.setObjectName("card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(20, 18, 20, 18)
        self.body.setSpacing(12)
        self.header = QHBoxLayout()
        self.header.setSpacing(10)
        if step is not None:
            self.header.addWidget(label(str(step), "step"))
        self.header.addWidget(label(title, "h2"))
        self.header.addStretch(1)
        self.body.addLayout(self.header)


class InfoBox(QFrame):
    """Dark inner box used for paths and results."""

    def __init__(self, parent: QWidget = None):
        super().__init__(parent)
        self.setObjectName("infoBox")
        self.layout_ = QVBoxLayout(self)
        self.layout_.setContentsMargins(12, 10, 12, 10)
        self.layout_.setSpacing(4)
