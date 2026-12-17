"""Core data models of the launcher."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import List, Optional

DEFAULT_HOST = "0.0.0.0"
DEFAULT_PORT = 8080


@dataclass(frozen=True)
class CaseSource:
    """One IPED case exposed by the web API (an entry of sources.json)."""

    id: str
    path: str

    def to_json(self) -> dict:
        """Return the sources.json representation."""
        return {"id": self.id, "path": self.path}


@dataclass(frozen=True)
class NetworkProfile:
    """A named host/port pair saved by the user."""

    name: str
    host: str
    port: int


@dataclass(frozen=True)
class NetworkSettings:
    """Network mode: automatic (0.0.0.0:8080) or manual host/port."""

    auto: bool = True
    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT

    def effective_host(self) -> str:
        """Host really used by the server."""
        return DEFAULT_HOST if self.auto else self.host.strip()

    def effective_port(self) -> int:
        """Port really used by the server."""
        return DEFAULT_PORT if self.auto else self.port


@dataclass
class AppConfig:
    """Everything the launcher persists between runs."""

    cases: List[CaseSource] = field(default_factory=list)
    jar_path: str = ""
    jar_manual: bool = False
    network: NetworkSettings = field(default_factory=NetworkSettings)
    profiles: List[NetworkProfile] = field(default_factory=list)
    xmx_mb: int = 0
    per_version_servers: bool = False
    theme: str = "dark"
    log_requests: bool = True

    def case_ids(self) -> set:
        """Return the set of ids in use."""
        return {case.id for case in self.cases}

    def has_case_path(self, path: str) -> bool:
        """Return True if a case with this folder already exists."""
        key = normalize_path(path)
        return any(normalize_path(case.path) == key for case in self.cases)

    def with_network(self, **changes) -> "AppConfig":
        """Return a copy with network fields changed."""
        new = replace(self)
        new.network = replace(self.network, **changes)
        return new

    def find_profile(self, name: str) -> Optional[NetworkProfile]:
        """Return the profile with this name, if any."""
        return next((p for p in self.profiles if p.name == name), None)


def normalize_path(path: str) -> str:
    """Normalize a path for comparison (case and separator insensitive)."""
    return path.replace("\\", "/").rstrip("/").lower()
