"""One iped-webapi.jar process with live output (SPEC RUN-02..05)."""
import locale
import subprocess
import threading
from typing import Callable, List, Optional

from .system import no_window_flags

MAX_LINES = 5000
STOP_TIMEOUT = 8

LineCallback = Callable[[str], None]


def decode_line(raw: bytes) -> str:
    """UTF-8 first (Java runs with UTF-8 output); else the system code page (cp1252/cp850 on Windows)."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode(locale.getpreferredencoding(False) or "latin-1", "replace")
    return text.rstrip("\r\n")
ExitCallback = Callable[[int, bool], None]


class ServerProcess:
    """Starts the java process, streams its lines and reports its exit."""

    def __init__(self, on_line: LineCallback, on_exit: ExitCallback, popen: Callable = subprocess.Popen):
        self._on_line, self._on_exit, self._popen = on_line, on_exit, popen
        self._process: Optional[subprocess.Popen] = None
        self._stop_requested = False
        self._lock = threading.Lock()
        self.lines: List[str] = []

    @property
    def is_running(self) -> bool:
        """True while the process is alive."""
        return self._process is not None and self._process.poll() is None

    def start(self, command: List[str], cwd: str) -> None:
        """Start the process. Raises OSError if the executable cannot run."""
        self._stop_requested = False
        self.lines = []
        self._process = self._popen(command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    stdin=subprocess.DEVNULL, creationflags=no_window_flags())
        threading.Thread(target=self._pump, args=(self._process,), daemon=True).start()

    def _pump(self, process: subprocess.Popen) -> None:
        for raw in iter(process.stdout.readline, b""):
            line = decode_line(raw)
            with self._lock:
                self.lines.append(line)
                del self.lines[:-MAX_LINES]
            self._on_line(line)
        process.stdout.close()
        code = process.wait()
        self._on_exit(code, self._stop_requested)

    def stop(self) -> None:
        """Terminate the process (kill after a timeout)."""
        process = self._process
        if process is None or process.poll() is not None:
            return
        self._stop_requested = True
        process.terminate()
        try:
            process.wait(timeout=STOP_TIMEOUT)
        except subprocess.TimeoutExpired:
            process.kill()

    def snapshot(self) -> List[str]:
        """Copy of the captured lines."""
        with self._lock:
            return list(self.lines)
