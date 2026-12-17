"""Install Java 11 with winget (SPEC FIX-04, FIX-05)."""
import shutil
import subprocess
from dataclasses import dataclass
from enum import Enum
from typing import Callable, List

from . import elevation
from .system import no_window_flags

WINGET_ID = "EclipseAdoptium.Temurin.11.JDK"
WINGET_ARGS: List[str] = ["install", "--id", WINGET_ID, "--exact", "--silent",
                          "--accept-package-agreements", "--accept-source-agreements"]
ADOPTIUM_URL = "https://adoptium.net/pt-BR/temurin/releases/?version=11"
_OK_CODES = {0, 0x8A15002B, 0x8A150061}


class InstallStatus(Enum):
    """Result of the installation attempt."""

    SUCCESS = "success"
    NO_WINGET = "no_winget"
    CANCELLED = "cancelled"
    FAILED = "failed"


@dataclass(frozen=True)
class InstallResult:
    """Status plus a message in Portuguese."""

    status: InstallStatus
    message: str


def winget_command_text() -> str:
    """Command shown to the user before the install."""
    return "winget " + subprocess.list2cmdline(WINGET_ARGS)


def is_success_code(code: int) -> bool:
    """winget: 0, 'no applicable upgrade' or 'already installed' count as success."""
    return (code & 0xFFFFFFFF) in _OK_CODES


class JavaInstaller:
    """Runs winget, elevated through UAC when the tool is not administrator."""

    def __init__(self, which: Callable = shutil.which, is_admin: Callable[[], bool] = elevation.is_admin,
                 run_elevated: Callable = elevation.run_elevated_and_wait, runner: Callable = subprocess.run):
        self._which, self._is_admin = which, is_admin
        self._run_elevated, self._runner = run_elevated, runner

    def winget_path(self) -> str:
        """Full path of winget.exe, or empty string."""
        return self._which("winget") or ""

    def install(self) -> InstallResult:
        """Install Temurin 11. Blocks until winget ends."""
        winget = self.winget_path()
        if not winget:
            return InstallResult(InstallStatus.NO_WINGET,
                                 "O winget não está disponível nesta máquina. Baixe o Java 11 na página do Temurin.")
        try:
            code = self._run(winget)
        except elevation.ElevationCancelled:
            return InstallResult(InstallStatus.CANCELLED, "A permissão de administrador foi negada.")
        except (elevation.ElevationError, OSError, subprocess.SubprocessError) as exc:
            return InstallResult(InstallStatus.FAILED, f"Não foi possível executar o winget: {exc}")
        if is_success_code(code):
            return InstallResult(InstallStatus.SUCCESS, "Java 11 instalado.")
        return InstallResult(InstallStatus.FAILED, f"O winget terminou com o código {code & 0xFFFFFFFF:#x}.")

    def _run(self, winget: str) -> int:
        if self._is_admin():
            result = self._runner([winget] + WINGET_ARGS, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                                  creationflags=no_window_flags(), errors="replace")
            return result.returncode
        return self._run_elevated(winget, WINGET_ARGS)
