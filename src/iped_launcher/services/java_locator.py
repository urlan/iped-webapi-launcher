"""Find Java runtimes on the machine (SPEC JAVA-01..03)."""
import glob
import os
import shutil
import subprocess
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from ..domain.java_version import (
    JavaCandidate,
    JavaOrigin,
    choose_best,
    parse_java_major,
    parse_java_version_text,
)
from ..domain.models import normalize_path
from .system import IS_WINDOWS, no_window_flags

JAVA_EXE = "java.exe" if IS_WINDOWS else "java"
_INSTALL_GLOBS = [
    r"{pf}\Eclipse Adoptium\*\bin\java.exe",
    r"{pf}\Java\*\bin\java.exe",
    r"{pf}\Zulu\*\bin\java.exe",
    r"{pf}\BellSoft\*\bin\java.exe",
    r"{pf}\Microsoft\jdk*\bin\java.exe",
    r"{pf}\Amazon Corretto\*\bin\java.exe",
    r"{pf}\Semeru\*\bin\java.exe",
]

Runner = Callable[..., subprocess.CompletedProcess]


def probe_java(path: str, origin: JavaOrigin, runner: Runner = subprocess.run) -> JavaCandidate:
    """Run `java -version` and read the version."""
    try:
        result = runner([path, "-version"], capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL,
                        creationflags=no_window_flags(), errors="replace")
        output = (result.stderr or "") + (result.stdout or "")
    except (OSError, subprocess.SubprocessError, ValueError):
        output = ""
    return JavaCandidate(path, parse_java_major(output), origin, parse_java_version_text(output))


def _registry_environment() -> Dict[str, str]:
    """Machine/user PATH and JAVA_HOME as saved now (sees installs done after start)."""
    if not IS_WINDOWS:
        return {}
    import winreg
    keys = [(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
            (winreg.HKEY_CURRENT_USER, r"Environment")]
    values: Dict[str, str] = {}
    for hive, sub in keys:
        for name in ("Path", "JAVA_HOME"):
            values[name] = values.get(name, "") + ";" + _read_reg(winreg, hive, sub, name)
    return {k: os.path.expandvars(v.strip(";")) for k, v in values.items()}


def _read_reg(winreg, hive, sub: str, name: str) -> str:
    try:
        with winreg.OpenKey(hive, sub) as key:
            return str(winreg.QueryValueEx(key, name)[0])
    except OSError:
        return ""


def _java_homes(env: Dict[str, str]) -> List[str]:
    homes = [h for h in env.get("JAVA_HOME", "").split(";") if h.strip()]
    return [str(Path(h.strip()) / "bin" / JAVA_EXE) for h in homes]


def _path_javas(env: Dict[str, str], which: Callable) -> List[str]:
    found = [which("java")]
    for path_value in (env.get("Path", ""), env.get("PATH", "")):
        if path_value:
            found.append(which("java", path=path_value))
    return [f for f in found if f]


def _installed_javas() -> List[str]:
    if not IS_WINDOWS:
        return []
    folders = {os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramW6432", "")}
    paths: List[str] = []
    for pf in filter(None, folders):
        for pattern in _INSTALL_GLOBS:
            paths += glob.glob(pattern.format(pf=pf))
    return sorted(paths, reverse=True)


def iped_java_paths(iped_root: Optional[Path]) -> List[str]:
    """java executables of the JRE shipped with IPED."""
    if not iped_root:
        return []
    names = ["java.exe", "java"]
    return [str(Path(iped_root) / "jre" / "bin" / n) for n in names if (Path(iped_root) / "jre" / "bin" / n).is_file()]


def candidate_paths(iped_root: Optional[Path], case_javas: Iterable[str] = (),
                    env: Optional[Dict[str, str]] = None,
                    which: Callable = shutil.which,
                    installed: Callable[[], List[str]] = _installed_javas) -> List[Tuple[str, JavaOrigin]]:
    """All java executables to try, in priority order, without duplicates."""
    env = dict(os.environ, **(env if env is not None else _registry_environment()))
    ordered = ([(p, JavaOrigin.CASE) for p in case_javas]
               + [(p, JavaOrigin.IPED) for p in iped_java_paths(iped_root)]
               + [(p, JavaOrigin.JAVA_HOME) for p in _java_homes(env)]
               + [(p, JavaOrigin.SYSTEM) for p in _path_javas(env, which)]
               + [(p, JavaOrigin.INSTALLED) for p in installed()])
    seen, result = set(), []
    for path, origin in ordered:
        key = normalize_path(str(path))
        if key not in seen and Path(path).is_file():
            seen.add(key)
            result.append((str(path), origin))
    return result


def find_java(iped_root: Optional[Path], case_javas: Iterable[str] = (),
              runner: Runner = subprocess.run, **kwargs) -> Tuple[Optional[JavaCandidate], List[JavaCandidate]]:
    """Probe every candidate and return (best supported, all probed)."""
    probed = [probe_java(p, o, runner) for p, o in candidate_paths(iped_root, case_javas, **kwargs)]
    return choose_best(probed), probed
