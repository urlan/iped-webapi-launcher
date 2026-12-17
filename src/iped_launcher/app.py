"""Application entry point."""
import sys

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from .ui.emblem import app_icon
from .ui.main_window import MainWindow
from .ui.theme import STYLE

APP_ID = "PF.IpedWebApiLauncher"


def _set_windows_app_id() -> None:
    """Give the taskbar its own icon group on Windows."""
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)


def main() -> int:
    """Start the graphical interface."""
    _set_windows_app_id()
    app = QApplication(sys.argv)
    app.setApplicationName("IPED WebAPI Launcher")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(STYLE)
    app.setWindowIcon(app_icon())
    window = MainWindow()
    window.showMaximized()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
