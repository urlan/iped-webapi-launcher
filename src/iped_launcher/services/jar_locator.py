"""Find iped-webapi.jar on disk (SPEC JAR-01, JAR-02)."""
import ctypes
import os
import threading
from pathlib import Path
from typing import Callable, Iterable, Iterator, List, Optional

from .case_discovery import is_case_folder
from .system import IS_WINDOWS
from .version_reader import JAR_NAME, read_jar_versions

DEFAULT_ROOTS = [r"C:\iped", r"C:\IPED"] if IS_WINDOWS else []
DEFAULT_DEPTH = 5
SCAN_DEPTH = 9
DRIVE_FIXED = 3
_SKIP_DIRS = {
    "windows", "$recycle.bin", "system volume information", "$windows.~bt", "$windows.~ws",
    "appdata", "node_modules", ".git", "proc", "sys", "dev", "index", "winsxs", "recovery",
}


def _subdirs(folder: str) -> List[str]:
    try:
        with os.scandir(folder) as entries:
            return [e.path for e in entries
                    if e.is_dir(follow_symlinks=False) and e.name.lower() not in _SKIP_DIRS]
    except OSError:
        return []


def _has_jar(folder: str) -> bool:
    return os.path.isfile(os.path.join(folder, JAR_NAME))


def iter_jars(root: str, max_depth: int, cancel: Optional[threading.Event] = None,
              on_folder: Optional[Callable[[str], None]] = None) -> Iterator[str]:
    """Yield every iped-webapi.jar under root, breadth first."""
    level = [root]
    for _ in range(max_depth + 1):
        next_level: List[str] = []
        for folder in level:
            if cancel is not None and cancel.is_set():
                return
            if on_folder:
                on_folder(folder)
            if _has_jar(folder):
                yield os.path.join(folder, JAR_NAME)
            next_level += _subdirs(folder)
        level = next_level


def is_inside_case(jar: str) -> bool:
    """True for the copy IPED places in <case>/iped/lib."""
    path = Path(jar)
    return path.parent.name.lower() == "lib" and is_case_folder(path.parent.parent.parent)


def _version_tuple(jar: str) -> tuple:
    version = read_jar_versions(Path(jar)).iped or ""
    return tuple(int(p) for p in version.replace("-", ".").split(".") if p.isdigit())


def rank_jars(jars: Iterable[str]) -> List[str]:
    """Installations first, then the newest version."""
    unique = list(dict.fromkeys(jars))
    return sorted(unique, key=lambda j: (is_inside_case(j), tuple(-n for n in _version_tuple(j))))


def find_in_default(roots: Iterable[str] = None, depth: int = DEFAULT_DEPTH) -> List[str]:
    """Search the usual install folders (C:\\iped)."""
    roots = DEFAULT_ROOTS if roots is None else roots
    found: List[str] = []
    seen = set()
    for root in roots:
        key = os.path.normcase(root)  # C:\iped and C:\IPED are the same folder on Windows
        if key in seen or not os.path.isdir(root):
            continue
        seen.add(key)
        found += list(iter_jars(root, depth))
    return rank_jars(found)


def fixed_drives() -> List[str]:
    """Local fixed drives (C:\\, D:\\ ...) on Windows, '/' elsewhere."""
    if not IS_WINDOWS:
        return ["/"]
    mask = ctypes.windll.kernel32.GetLogicalDrives()
    drives = [f"{chr(65 + i)}:\\" for i in range(26) if mask & (1 << i)]
    return [d for d in drives if ctypes.windll.kernel32.GetDriveTypeW(d) == DRIVE_FIXED]


def scan_drives(cancel: threading.Event, on_folder: Callable[[str], None] = None,
                drives: Iterable[str] = None, depth: int = SCAN_DEPTH) -> List[str]:
    """Search all local drives; stops early when cancel is set."""
    found: List[str] = []
    for drive in (fixed_drives() if drives is None else drives):
        found += list(iter_jars(drive, depth, cancel, on_folder))
    return rank_jars(found)
