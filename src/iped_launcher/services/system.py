"""Operating system helpers: process flags, memory, OS description."""
import ctypes
import os
import platform
import sys
from typing import Optional

IS_WINDOWS = sys.platform == "win32"
CREATE_NO_WINDOW = 0x08000000


def no_window_flags() -> int:
    """creationflags that hide the console window of child processes on Windows."""
    return CREATE_NO_WINDOW if IS_WINDOWS else 0


def os_description() -> str:
    """Short description of the operating system."""
    return f"{platform.system()} {platform.release()} ({platform.version()}, {platform.machine()})"


class _MemoryStatus(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]


def _windows_total_ram() -> Optional[int]:
    status = _MemoryStatus()
    status.dwLength = ctypes.sizeof(_MemoryStatus)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return None
    return status.ullTotalPhys // (1024 * 1024)


def _posix_total_ram() -> Optional[int]:
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") // (1024 * 1024)
    except (ValueError, OSError, AttributeError):
        return None


def total_ram_mb() -> Optional[int]:
    """Physical memory in MB, or None if unknown."""
    try:
        return _windows_total_ram() if IS_WINDOWS else _posix_total_ram()
    except (OSError, AttributeError):
        return None
