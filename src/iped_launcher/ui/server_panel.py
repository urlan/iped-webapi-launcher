"""Server control, health check and live log (SPEC RUN-03..08)."""
from typing import List

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QGridLayout

from .widgets import Card, InfoBox, button, label, set_role


class ServerPanel(Card):
    """Start/stop button, API addresses, health and actions."""

    start_requested = Signal()
    stop_requested = Signal()
    open_requested = Signal()
    health_requested = Signal()
    ai_requested = Signal()

    def __init__(self, parent=None):
        super().__init__("Servidor", parent=parent)
        self.start_button = button("▶  Iniciar servidor", "big")
        self.start_button.clicked.connect(self._start_stop)
        self.body.addWidget(self.start_button)
        box = InfoBox()
        box.layout_.addWidget(label("ENDEREÇO DA API", "caps"))
        self.url_label = label("http://127.0.0.1:8080/sources", "mono", wrap=True, selectable=True)
        box.layout_.addWidget(self.url_label)
        self.body.addWidget(box)
        grid = QGridLayout()
        self.open_button = button("Abrir no navegador")
        self.health_button = button("Testar saúde")
        self.open_button.clicked.connect(self.open_requested.emit)
        self.health_button.clicked.connect(self.health_requested.emit)
        grid.addWidget(self.open_button, 0, 0)
        grid.addWidget(self.health_button, 0, 1)
        self.body.addLayout(grid)
        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setProperty("role", "sep")
        self.body.addWidget(line)
        self.body.addWidget(label("TESTE DE SAÚDE", "caps"))
        self.health_label = label("Inicie o servidor para testar.", "muted", wrap=True)
        self.health_ids = label("", "mono", wrap=True)
        self.body.addWidget(self.health_label)
        self.body.addWidget(self.health_ids)
        ai = button("Pedir ajuda a uma IA", "ghost",
                    "Copia uma pergunta completa sobre o estado atual para colar no ChatGPT, Claude, Gemini, etc.")
        ai.clicked.connect(self.ai_requested.emit)
        self.body.addWidget(ai)
        self._running = False
        self.set_state("stopped")

    def _start_stop(self) -> None:
        (self.stop_requested if self._running else self.start_requested).emit()

    def set_state(self, state: str) -> None:
        """stopped | checking | starting | running."""
        self._running = state in ("starting", "running")
        texts = {"stopped": "▶  Iniciar servidor", "checking": "Verificando…",
                 "starting": "■  Parar servidor", "running": "■  Parar servidor"}
        self.start_button.setText(texts[state])
        set_role(self.start_button, "kind", "stop" if self._running else "big")
        self.start_button.setEnabled(state != "checking")
        self.open_button.setEnabled(self._running)
        self.health_button.setEnabled(self._running)

    def set_urls(self, urls: List[str], network_urls: List[str] = None) -> None:
        """Show, per server, the address on this machine and the address on the network."""
        lines = []
        for index, url in enumerate(urls):
            lines.append(f"Nesta máquina: {url}/sources")
            other = network_urls[index] if network_urls and index < len(network_urls) else ""
            if other and other != url:
                lines.append(f"Na rede:       {other}/sources")
        self.url_label.setText("\n".join(lines))

    def set_health(self, text: str, ok: bool = None, ids: str = "") -> None:
        """Show the result of the last health check (ok None = neutral)."""
        prefix = "" if ok is None else ("✓ " if ok else "✕ ")
        self.health_label.setText(prefix + text)
        set_role(self.health_label, "role", "muted" if ok is None else ("ok" if ok else "bad"))
        self.health_ids.setText(ids)
