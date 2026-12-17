"""Problems found before or during the start, with automatic fixes and 'copy for an AI' (SPEC FIX, IA)."""
from typing import Callable, List

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFrame, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from ..domain.issues import Issue
from .widgets import Card, button, label, set_role

FixCallback = Callable[[Issue, Callable[[bool, str], None]], None]
NO_PROBLEMS = "Nenhum problema encontrado. Quando o servidor falhar, a causa e a correção aparecem aqui."


class IssueCard(QFrame):
    """One problem and its 'Corrigir' button."""

    def __init__(self, issue: Issue, on_fix: FixCallback, parent: QWidget = None):
        super().__init__(parent)
        self.setObjectName("issueCard")
        self.issue, self._on_fix = issue, on_fix
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)
        top = QHBoxLayout()
        top.addWidget(label(issue.title, "h2"), 1)
        self.badge = label("Erro" if issue.is_error else "Aviso", "badgeBad" if issue.is_error else "badgeWarn")
        top.addWidget(self.badge)
        layout.addLayout(top)
        layout.addWidget(label(issue.cause, wrap=True, selectable=True))
        if issue.evidence:
            layout.addWidget(label(issue.evidence, "evidence", wrap=True, selectable=True))
        bottom = QHBoxLayout()
        self.solution = label(f"Solução: {issue.solution}", "muted", wrap=True)
        bottom.addWidget(self.solution, 1)
        self.fix_button = button("Corrigir", "primary", issue.fix.value)
        self.fix_button.setVisible(issue.has_fix)
        self.fix_button.clicked.connect(self._fix)
        bottom.addWidget(self.fix_button, 0, Qt.AlignBottom)
        layout.addLayout(bottom)

    def _fix(self) -> None:
        self.fix_button.setEnabled(False)
        self.fix_button.setText("Corrigindo…")
        self._on_fix(self.issue, self._done)

    def _done(self, ok: bool, message: str) -> None:
        if ok:
            self.badge.setText("Corrigido")
            set_role(self.badge, "role", "badgeOk")
            self.fix_button.hide()
            self.solution.setText(message or "Correção aplicada.")
            set_role(self.solution, "role", "ok")
            return
        self.fix_button.setEnabled(True)
        self.fix_button.setText("Corrigir")
        if message:
            self.solution.setText(message)
            set_role(self.solution, "role", "bad")


class DiagnosticsPanel(Card):
    """Card in the 'Log e diagnóstico' tab with the last problems found."""

    retry_requested = Signal()

    def __init__(self, on_fix: FixCallback, prompt_provider: Callable[[], str], parent: QWidget = None):
        super().__init__("Diagnóstico", parent=parent)
        self._on_fix, self._prompt_provider = on_fix, prompt_provider
        self.ai_button = button("Copiar pergunta para IA", "outline",
                                "Copia o problema completo. Cole no ChatGPT, Claude, Gemini ou outra IA.")
        self.ai_button.clicked.connect(self.copy_prompt)
        self.retry_button = button("Tentar iniciar de novo", "primary")
        self.retry_button.clicked.connect(self.retry_requested.emit)
        self.header.addWidget(self.ai_button)
        self.header.addWidget(self.retry_button)
        self.summary = label(NO_PROBLEMS, "muted", wrap=True)
        self.body.addWidget(self.summary)
        self.copied_label = label("", "ok", wrap=True)
        self.copied_label.hide()
        self.body.addWidget(self.copied_label)
        self.body.addWidget(self._build_area(), 1)
        self.cards: List[IssueCard] = []
        self.retry_button.hide()

    def _build_area(self) -> QScrollArea:
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        inner = QWidget()
        inner.setObjectName("content")
        self.column = QVBoxLayout(inner)
        self.column.setSpacing(10)
        self.column.setContentsMargins(0, 0, 6, 0)
        self.column.addStretch(1)
        self.area.setWidget(inner)
        self.area.setMinimumHeight(240)
        self.area.hide()
        return self.area

    def show_issues(self, title: str, issues: List[Issue]) -> None:
        """Replace the cards with the new problems."""
        for card in self.cards:
            card.setParent(None)
            card.deleteLater()
        self.cards = [IssueCard(issue, self._on_fix) for issue in issues]
        for index, card in enumerate(self.cards):
            self.column.insertWidget(index, card)
        n = len(issues)
        self.summary.setText(f"{title}: {n} problema{'s' if n != 1 else ''}. Use “Corrigir” ou copie a "
                             "pergunta para uma IA." if n else NO_PROBLEMS)
        set_role(self.summary, "role", "bad" if n else "muted")
        self.area.setVisible(bool(n))
        self.retry_button.setVisible(bool(n))
        self.copied_label.hide()

    def clear(self) -> None:
        """No problem to show."""
        self.show_issues("", [])

    def copy_prompt(self) -> None:
        """Copy the ready-to-paste question for an AI."""
        QGuiApplication.clipboard().setText(self._prompt_provider())
        self.copied_label.setText("✓ Pergunta copiada. Abra a sua IA (ChatGPT, Claude, Gemini…), "
                                  "cole com Ctrl+V e envie.")
        self.copied_label.show()
