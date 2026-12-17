"""What will be started: one or more servers, each with its jar, Java, port and cases."""
from dataclasses import dataclass, field
from typing import List, Optional

from .command import LOCAL_HOST, api_base_url, build_command, iped_root_from_jar
from .issues import Issue
from .java_version import JavaCandidate
from .models import CaseSource
from .versions import VersionInfo


@dataclass(frozen=True)
class ServerPlan:
    """One iped-webapi.jar process to start."""

    label: str
    jar: str
    java: Optional[JavaCandidate]
    host: str
    port: int
    cases: List[CaseSource]
    versions: VersionInfo = VersionInfo()
    backend_port: Optional[int] = None

    @property
    def base_url(self) -> str:
        """Public URL of the API from this machine."""
        return api_base_url(self.host, self.port)

    @property
    def jar_address(self) -> tuple:
        """Where the jar itself listens: behind the proxy on 127.0.0.1, or the public address."""
        return (LOCAL_HOST, self.backend_port) if self.backend_port else (self.host, self.port)

    @property
    def backend_url(self) -> str:
        """URL that reaches the jar directly (used by the startup health polling)."""
        return api_base_url(*self.jar_address)

    @property
    def working_dir(self) -> str:
        """IPED root folder: the jar's lib folder parent."""
        from pathlib import Path
        return str(iped_root_from_jar(Path(self.jar)))

    def command(self, sources_file: str, xmx_mb: int = 0) -> List[str]:
        """Command line for this server."""
        java = self.java.path if self.java else "java"
        host, port = self.jar_address
        return build_command(java, self.jar, sources_file, host, port, xmx_mb)


@dataclass
class PreflightResult:
    """Issues found before start and, when there is no error, the servers to start."""

    issues: List[Issue] = field(default_factory=list)
    plans: List[ServerPlan] = field(default_factory=list)

    @property
    def errors(self) -> List[Issue]:
        """Blocking issues."""
        return [i for i in self.issues if i.is_error]

    @property
    def ok(self) -> bool:
        """True when the servers can start."""
        return not self.errors and bool(self.plans)
