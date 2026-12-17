"""IPED / Lucene version comparison and grouping of cases by version."""
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from .models import CaseSource, normalize_path

UNKNOWN = "desconhecida"


@dataclass(frozen=True)
class VersionInfo:
    """Versions of IPED and Lucene found for a jar or a case."""

    iped: Optional[str] = None
    lucene: Optional[str] = None

    def label(self) -> str:
        """Short text for the interface."""
        parts = []
        if self.iped:
            parts.append(f"IPED {self.iped}")
        if self.lucene:
            parts.append(f"Lucene {self.lucene}")
        return " · ".join(parts) if parts else "Versão desconhecida"

    def key(self) -> str:
        """Grouping key: the IPED version, else the Lucene major version."""
        if self.iped:
            return f"IPED {self.iped}"
        major = lucene_major(self.lucene)
        return f"Lucene {major}" if major else UNKNOWN


@dataclass(frozen=True)
class CaseRuntime:
    """What a case folder carries: its versions, own jar and own JRE."""

    versions: VersionInfo = VersionInfo()
    own_jar: Optional[str] = None
    own_java: Optional[str] = None


def lucene_major(version: Optional[str]) -> Optional[int]:
    """Return the major number of a Lucene version string."""
    if not version:
        return None
    head = version.split(".")[0]
    return int(head) if head.isdigit() else None


def _major_minor(version: Optional[str]) -> Optional[str]:
    """'4.3.1' -> '4.3'."""
    return ".".join(version.split(".")[:2]) if version else None


def are_compatible(case: VersionInfo, jar: VersionInfo) -> bool:
    """True unless known versions prove the jar cannot open the case.

    The Lucene major version decides (the index format). Without it, IPED
    major.minor decides, so patch releases (4.3.0 x 4.3.1) are compatible.
    """
    case_major, jar_major = lucene_major(case.lucene), lucene_major(jar.lucene)
    if case_major and jar_major:
        return case_major == jar_major
    if case.iped and jar.iped:
        return _major_minor(case.iped) == _major_minor(jar.iped)
    return True


def incompatible_cases(cases: List[CaseSource], runtimes: Dict[str, CaseRuntime],
                       jar: VersionInfo) -> List[CaseSource]:
    """Return the cases the selected jar cannot open."""
    return [c for c in cases
            if not are_compatible(runtime_of(runtimes, c).versions, jar)]


def runtime_of(runtimes: Dict[str, CaseRuntime], case: CaseSource) -> CaseRuntime:
    """Look up the runtime of a case by normalized path."""
    return runtimes.get(normalize_path(case.path), CaseRuntime())


def group_by_version(cases: List[CaseSource],
                     runtimes: Dict[str, CaseRuntime]) -> List[Tuple[str, List[CaseSource]]]:
    """Group cases by version key, keeping the order of first appearance."""
    groups: Dict[str, List[CaseSource]] = {}
    for case in cases:
        groups.setdefault(runtime_of(runtimes, case).versions.key(), []).append(case)
    return list(groups.items())
