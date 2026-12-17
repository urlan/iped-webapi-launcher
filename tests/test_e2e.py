"""End-to-end: preflight + ServerManager + real Java running the fake iped-webapi.jar."""
import socket
import threading
import time

import pytest
from fake_iped import javac_available, make_fake_install
from helpers import make_case

from iped_launcher.domain.error_rules import analyze_log
from iped_launcher.domain.models import AppConfig, CaseSource, NetworkSettings
from iped_launcher.services.health import check_health
from iped_launcher.services.network import find_free_block
from iped_launcher.services.preflight import Preflight
from iped_launcher.services.server_manager import LaunchError, ServerManager

pytestmark = pytest.mark.skipif(not javac_available(), reason="JDK not installed")


class Collector:
    def __init__(self):
        self.lines, self.exits, self.exited = [], [], threading.Event()

    def on_line(self, index, line):
        self.lines.append(line)

    def on_exit(self, index, code, requested):
        self.exits.append((index, code, requested))
        self.exited.set()


def wait_health(url, seconds=20):
    deadline = time.time() + seconds
    while time.time() < deadline:
        result = check_health(url, timeout=1)
        if result.ok:
            return result
        time.sleep(0.3)
    return result


def config_for(tmp_path, cases, port, **kw):
    jar = make_fake_install(tmp_path / "iped")
    return AppConfig(cases=cases, jar_path=str(jar), network=NetworkSettings(False, "127.0.0.1", port), **kw)


def test_full_start_health_and_stop(tmp_path):
    port = find_free_block("127.0.0.1", 18080)
    case = make_case(tmp_path, "Celular João", "4.2.0", "9.2.0")
    config = config_for(tmp_path, [CaseSource("celular-joao", str(case))], port)
    result = Preflight().run(config)
    assert result.ok, result.issues
    events = Collector()
    manager = ServerManager(tmp_path / "run", events.on_line, events.on_exit)
    manager.start(result.plans)
    health = wait_health(result.plans[0].base_url)
    assert health.ok and health.ids == ["celular-joao"]
    assert any("Jersey app started" in line for line in events.lines)
    manager.stop_all()
    assert events.exited.wait(10)
    assert events.exits[0][2] is True


def test_runtime_errors_are_diagnosed(tmp_path):
    port = find_free_block("127.0.0.1", 18180)
    case = make_case(tmp_path, "c1", "4.2.0", "9.2.0")
    (case / "iped" / "index" / "TOO_OLD").write_text("")
    config = config_for(tmp_path, [CaseSource("c1", str(case))], port)
    result = Preflight().run(config)
    events = Collector()
    manager = ServerManager(tmp_path / "run", events.on_line, events.on_exit)
    manager.start(result.plans)
    assert events.exited.wait(20)
    assert events.exits[0][1] != 0
    assert [i.code for i in analyze_log(manager.lines_of(0))] == ["ERR-09"]


def test_port_taken_after_preflight(tmp_path):
    port = find_free_block("127.0.0.1", 18280)
    case = make_case(tmp_path, "c1", "4.2.0", "9.2.0")
    config = config_for(tmp_path, [CaseSource("c1", str(case))], port)
    result = Preflight().run(config)
    blocker = socket.socket()
    blocker.bind(("127.0.0.1", port))
    blocker.listen(1)
    try:
        events = Collector()
        manager = ServerManager(tmp_path / "run", events.on_line, events.on_exit)
        manager.start(result.plans)
        assert events.exited.wait(20)
        assert "ERR-03" in [i.code for i in analyze_log(manager.lines_of(0))]
    finally:
        blocker.close()


def test_per_version_two_servers(tmp_path):
    port = find_free_block("127.0.0.1", 18380, count=2)
    new = make_case(tmp_path, "new", "4.2.0", "9.2.0")
    old = make_case(tmp_path, "old", "", "8.11.1")
    make_fake_install(old / "iped" / "lib" / "..", "4.1.4", "8.11.1")
    (old / "iped" / "lib" / "iped-webapi.jar").write_bytes(
        (old / "iped" / "iped-4.1.4" / "lib" / "iped-webapi.jar").read_bytes())
    config = config_for(tmp_path, [CaseSource("new", str(new)), CaseSource("old", str(old))], port,
                        per_version_servers=True)
    result = Preflight().run(config)
    assert result.ok, result.issues
    assert [p.port for p in result.plans] == [port, port + 1]
    events = Collector()
    manager = ServerManager(tmp_path / "run", events.on_line, events.on_exit)
    manager.start(result.plans)
    try:
        assert wait_health(result.plans[0].base_url).ids == ["new"]
        assert wait_health(result.plans[1].base_url).ids == ["old"]
    finally:
        manager.stop_all()


def test_launch_error_when_java_missing(tmp_path):
    case = make_case(tmp_path, "c1")
    config = config_for(tmp_path, [CaseSource("c1", str(case))], 18480)
    plan = Preflight().run(config).plans[0]
    from dataclasses import replace
    from iped_launcher.domain.java_version import JavaCandidate
    broken = replace(plan, java=JavaCandidate(str(tmp_path / "nojava"), 11))
    manager = ServerManager(tmp_path / "run", lambda i, l: None, lambda i, c, r: None)
    with pytest.raises(LaunchError):
        manager.start([broken])


def test_requests_are_logged_through_proxy(tmp_path):
    port = find_free_block("127.0.0.1", 18580)
    case = make_case(tmp_path, "c1", "4.2.0", "9.2.0")
    config = config_for(tmp_path, [CaseSource("c1", str(case))], port)
    result = Preflight().run(config)
    events = Collector()
    records = []
    manager = ServerManager(tmp_path / "run", events.on_line, events.on_exit)
    manager.start(result.plans, on_request=lambda index, record: records.append((index, record)))
    try:
        plan = manager.plans[0]
        assert plan.backend_port and plan.backend_port != port
        assert "--port=%d" % plan.backend_port in manager.commands[0]
        assert "--host=127.0.0.1" in manager.commands[0]
        assert wait_health(plan.backend_url).ok
        assert records == []
        health = check_health(plan.base_url)
        assert health.ok and health.ids == ["c1"]
        deadline = time.time() + 5
        while not records and time.time() < deadline:
            time.sleep(0.01)
        assert records[-1][0] == 0 and records[-1][1].target == "/sources" and records[-1][1].status == 200
    finally:
        manager.stop_all()
    assert events.exited.wait(10)
    from iped_launcher.services.network import is_port_free
    assert is_port_free("127.0.0.1", port)
