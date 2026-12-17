"""Run blocking functions in a thread pool and deliver results on the GUI thread (NFR-05)."""
import sys
import traceback
from typing import Any, Callable, Optional

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot


class _Signals(QObject):
    done = Signal(object)
    failed = Signal(str)


class _Task(QRunnable):
    def __init__(self, fn: Callable[[], Any], signals: _Signals):
        super().__init__()
        self.fn, self.signals = fn, signals

    @Slot()
    def run(self) -> None:
        try:
            result = self.fn()
        except Exception as exc:  # report every failure to the GUI instead of losing it
            if sys.stderr is not None:  # None in a windowed (no console) executable
                traceback.print_exc()
            self.signals.failed.emit(f"{type(exc).__name__}: {exc}")
            return
        self.signals.done.emit(result)


class Background:
    """Keeps signal objects alive until each task finishes."""

    def __init__(self, pool: Optional[QThreadPool] = None):
        self.pool = pool or QThreadPool.globalInstance()
        self._alive = set()

    def run(self, fn: Callable[[], Any], on_done: Callable[[Any], None] = None,
            on_error: Callable[[str], None] = None) -> None:
        """Execute fn in a worker thread; callbacks run on the GUI thread."""
        signals = _Signals()
        self._alive.add(signals)

        def finish_ok(result):
            self._alive.discard(signals)
            if on_done:
                on_done(result)

        def finish_error(message):
            self._alive.discard(signals)
            if on_error:
                on_error(message)
        signals.done.connect(finish_ok)
        signals.failed.connect(finish_error)
        self.pool.start(_Task(fn, signals))

    def wait(self, msecs: int = 30000) -> bool:
        """Wait for all tasks (used on exit and in tests)."""
        return self.pool.waitForDone(msecs)


class LineBridge(QObject):
    """Moves process output from reader threads to the GUI thread."""

    line = Signal(int, str)
    exited = Signal(int, int, bool)
    progress = Signal(str)
    request = Signal(int, object)
