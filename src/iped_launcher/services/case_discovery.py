"""Detection of IPED case folders (SPEC CAS-05, CAS-06)."""
import os
from pathlib import Path
from typing import List

MODULE_DIR = "iped"
REQUIRED_SUBDIRS = ("index", "lib", "data")
MAX_DEPTH = 3
_SKIP = {"$recycle.bin", "system volume information", "windows"}


def is_case_folder(path) -> bool:
    """Same rule as IPEDSource.checkIfIsCaseFolder."""
    module = Path(path) / MODULE_DIR
    return all((module / sub).is_dir() for sub in REQUIRED_SUBDIRS)


def missing_parts(path) -> List[str]:
    """Return the required sub folders that do not exist."""
    module = Path(path) / MODULE_DIR
    return [f"{MODULE_DIR}\\{sub}" for sub in REQUIRED_SUBDIRS if not (module / sub).is_dir()]


def _children(folder: Path) -> List[Path]:
    try:
        entries = sorted(os.scandir(folder), key=lambda e: e.name.lower())
    except OSError:
        return []
    return [Path(e.path) for e in entries
            if e.is_dir(follow_symlinks=False) and e.name.lower() not in _SKIP]


def find_cases(root, max_depth: int = MAX_DEPTH) -> List[Path]:
    """Find case folders under root (root itself included). Do not enter cases."""
    found: List[Path] = []
    pending = [(Path(root), 0)]
    while pending:
        folder, depth = pending.pop(0)
        if is_case_folder(folder):
            found.append(folder)
        elif depth < max_depth:
            pending += [(child, depth + 1) for child in _children(folder)]
    return found
