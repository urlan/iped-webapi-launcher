"""Starts and stops every planned server (one per IPED version when needed)."""
from dataclasses import replace
from pathlib import Path
from typing import Callable, List, Optional

from ..domain.plans import ServerPlan
from .config_store import write_sources_file
from ..domain.requests_log import RequestRecord
from .request_proxy import RequestProxy, free_local_port
from .server_process import ServerProcess

LineHandler = Callable[[int, str], None]
ExitHandler = Callable[[int, int, bool], None]
RequestHandler = Callable[[int, RequestRecord], None]


class LaunchError(Exception):
    """A server could not be started (for example, java.exe missing)."""

    def __init__(self, plan: ServerPlan, command: List[str], cause: Exception, stage: str = "java"):
        super().__init__(str(cause))
        self.plan, self.command, self.cause, self.stage = plan, command, cause, stage


class ServerManager:
    """Owns the ServerProcess objects of the current run."""

    def __init__(self, sources_dir: Path, on_line: LineHandler, on_exit: ExitHandler,
                 process_factory: Callable = ServerProcess):
        self.sources_dir = Path(sources_dir)
        self._on_line, self._on_exit, self._factory = on_line, on_exit, process_factory
        self.plans: List[ServerPlan] = []
        self.processes: List[ServerProcess] = []
        self.proxies: List[RequestProxy] = []
        self.commands: List[List[str]] = []

    @property
    def any_running(self) -> bool:
        """True while a server process is alive or a proxy still holds its port."""
        return bool(self.proxies) or any(p.is_running for p in self.processes)

    def start(self, plans: List[ServerPlan], xmx_mb: int = 0, on_request: Optional[RequestHandler] = None) -> None:
        """Start every plan. With on_request, a logging proxy sits in front of each jar.

        On failure, stops what started and raises LaunchError.
        """
        self.stop_all()
        self.processes, self.proxies, self.commands = [], [], []
        self.plans = [replace(p, backend_port=free_local_port()) if on_request else p for p in plans]
        for index, plan in enumerate(self.plans):
            if on_request:
                self._start_proxy(plan, lambda record, i=index: on_request(i, record))
            self._start_process(index, plan, xmx_mb)

    def _start_proxy(self, plan: ServerPlan, on_request: Callable[[RequestRecord], None]) -> None:
        try:
            proxy = RequestProxy(plan.host, plan.port, plan.backend_port, on_request)
        except OSError as exc:
            self.stop_all()
            raise LaunchError(plan, [], exc, stage="proxy") from exc
        proxy.start()
        self.proxies.append(proxy)

    def _start_process(self, index: int, plan: ServerPlan, xmx_mb: int) -> None:
        sources = write_sources_file(plan.cases, self.sources_dir / f"sources-{plan.port}.json")
        command = plan.command(str(sources), xmx_mb)
        self.commands.append(command)
        process = self._factory(self._line_handler(index), self._exit_handler(index))
        try:
            process.start(command, plan.working_dir)
        except OSError as exc:
            self.stop_all()
            raise LaunchError(plan, command, exc) from exc
        self.processes.append(process)

    def _line_handler(self, index: int):
        return lambda line: self._on_line(index, line)

    def _exit_handler(self, index: int):
        return lambda code, requested: self._on_exit(index, code, requested)

    def stop_all(self) -> None:
        """Stop every process and proxy."""
        for process in self.processes:
            process.stop()
        for proxy in self.proxies:
            proxy.stop()
        self.proxies = []

    def lines_of(self, index: int) -> List[str]:
        """Captured output of one server."""
        return self.processes[index].snapshot() if 0 <= index < len(self.processes) else []
