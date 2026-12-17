"""Java version parsing and selection (SPEC JAVA-02, JAVA-03)."""
import re
from dataclasses import dataclass
from enum import IntEnum
from typing import Iterable, Optional

MIN_JAVA = 11
PREFERRED_JAVA = 11
_VERSION = re.compile(r'version "(\d+)(?:\.(\d+))?')


class JavaOrigin(IntEnum):
    """Where a Java runtime was found. Lower value = higher priority."""

    CASE = 0
    IPED = 1
    JAVA_HOME = 2
    SYSTEM = 3
    INSTALLED = 4


ORIGIN_LABELS = {
    JavaOrigin.CASE: "JRE do próprio caso",
    JavaOrigin.IPED: "JRE interno do IPED",
    JavaOrigin.JAVA_HOME: "JAVA_HOME",
    JavaOrigin.SYSTEM: "Java do sistema (PATH)",
    JavaOrigin.INSTALLED: "Java instalado",
}


@dataclass(frozen=True)
class JavaCandidate:
    """A java executable and its major version (None if unknown)."""

    path: str
    major: Optional[int]
    origin: JavaOrigin = JavaOrigin.SYSTEM
    version_text: str = ""

    @property
    def is_supported(self) -> bool:
        """True when the version is known and >= MIN_JAVA."""
        return self.major is not None and self.major >= MIN_JAVA

    def describe(self) -> str:
        """Human readable label in Portuguese."""
        version = self.version_text or (str(self.major) if self.major else "?")
        return f"Java {version} — {ORIGIN_LABELS[self.origin]}"


def parse_java_major(output: str) -> Optional[int]:
    """Read the major version from `java -version` output."""
    match = _VERSION.search(output or "")
    if not match:
        return None
    first = int(match.group(1))
    if first == 1 and match.group(2):
        return int(match.group(2))
    return first


def parse_java_version_text(output: str) -> str:
    """Return the full version string, e.g. 11.0.13."""
    match = re.search(r'version "([^"]+)"', output or "")
    return match.group(1) if match else ""


def _rank(candidate: JavaCandidate) -> tuple:
    is_iped = candidate.origin in (JavaOrigin.CASE, JavaOrigin.IPED)
    return (not is_iped, candidate.major != PREFERRED_JAVA, -(candidate.major or 0), candidate.origin)


def choose_best(candidates: Iterable[JavaCandidate]) -> Optional[JavaCandidate]:
    """Pick the best supported candidate, or None."""
    supported = [c for c in candidates if c.is_supported]
    return min(supported, key=_rank) if supported else None
