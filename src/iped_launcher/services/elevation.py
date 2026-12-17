"""Administrator privilege handling through the Windows UAC (SPEC FIX-04, FIX-06)."""
import ctypes
import subprocess
import sys
from ctypes import wintypes
from typing import List

from .system import IS_WINDOWS

SW_SHOWNORMAL = 1
SEE_MASK_NOCLOSEPROCESS = 0x00000040
SEE_MASK_NOASYNC = 0x00000100
INFINITE = 0xFFFFFFFF
ERROR_CANCELLED = 1223


class ElevationCancelled(Exception):
    """The user answered 'No' in the UAC prompt."""


class ElevationError(Exception):
    """The elevated process could not be started."""


class _ShellExecuteInfo(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("fMask", ctypes.c_ulong), ("hwnd", wintypes.HWND),
                ("lpVerb", wintypes.LPCWSTR), ("lpFile", wintypes.LPCWSTR),
                ("lpParameters", wintypes.LPCWSTR), ("lpDirectory", wintypes.LPCWSTR),
                ("nShow", ctypes.c_int), ("hInstApp", wintypes.HINSTANCE), ("lpIDList", ctypes.c_void_p),
                ("lpClass", wintypes.LPCWSTR), ("hkeyClass", wintypes.HKEY), ("dwHotKey", wintypes.DWORD),
                ("hIconOrMonitor", wintypes.HANDLE), ("hProcess", wintypes.HANDLE)]


def is_admin() -> bool:
    """True when the current process has administrator rights."""
    if not IS_WINDOWS:
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (OSError, AttributeError):
        return False


def _shell_execute_runas(file: str, params: str) -> int:
    info = _ShellExecuteInfo()
    info.cbSize = ctypes.sizeof(info)
    info.fMask = SEE_MASK_NOCLOSEPROCESS | SEE_MASK_NOASYNC
    info.lpVerb, info.lpFile, info.lpParameters, info.nShow = "runas", file, params, SW_SHOWNORMAL
    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    shell32.ShellExecuteExW.argtypes = [ctypes.POINTER(_ShellExecuteInfo)]
    shell32.ShellExecuteExW.restype = wintypes.BOOL
    if not shell32.ShellExecuteExW(ctypes.byref(info)):
        error = ctypes.get_last_error()
        if error == ERROR_CANCELLED:
            raise ElevationCancelled()
        raise ElevationError(f"ShellExecuteEx falhou (código {error}).")
    return info.hProcess


def _kernel32():
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.WaitForSingleObject.restype = wintypes.DWORD
    kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel32.GetExitCodeProcess.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    return kernel32


def run_elevated_and_wait(file: str, args: List[str]) -> int:
    """Start a program as administrator (UAC prompt) and return its exit code."""
    if not IS_WINDOWS:
        raise ElevationError("Elevação disponível somente no Windows.")
    kernel32 = _kernel32()
    handle = _shell_execute_runas(file, subprocess.list2cmdline(args))
    if not handle:
        return 0
    try:
        kernel32.WaitForSingleObject(handle, INFINITE)
        code = wintypes.DWORD()
        kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        return code.value
    finally:
        kernel32.CloseHandle(handle)


def _self_command() -> tuple:
    if getattr(sys, "frozen", False):
        return sys.executable, subprocess.list2cmdline(sys.argv[1:])
    args = list(getattr(sys, "orig_argv", [sys.executable] + sys.argv))[1:]
    return sys.executable, subprocess.list2cmdline(args)


def relaunch_as_admin() -> bool:
    """Start a new elevated copy of this program. Return True if it started."""
    if not IS_WINDOWS:
        return False
    file, params = _self_command()
    try:
        handle = _shell_execute_runas(file, params)
    except (ElevationCancelled, ElevationError):
        return False
    if handle:
        _kernel32().CloseHandle(handle)
    return True
