"""Tests for network, health, process, Java and jar location, and the Java installer."""
import json
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from helpers import make_case, make_jar

from iped_launcher.domain.java_version import JavaOrigin
from iped_launcher.services import elevation
from iped_launcher.services.health import HealthResult, check_health, summarize
from iped_launcher.services.jar_locator import find_in_default, is_inside_case, rank_jars, scan_drives
from iped_launcher.services.java_installer import InstallStatus, JavaInstaller, is_success_code
from iped_launcher.services.java_locator import candidate_paths, find_java, probe_java
from iped_launcher.services.network import find_free_block, is_port_free, primary_ipv4
from iped_launcher.services.server_process import ServerProcess


@pytest.fixture
def listening_port():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    sock.listen(1)
    yield sock.getsockname()[1]
    sock.close()


class TestNetwork:
    def test_busy_port(self, listening_port):
        assert not is_port_free("0.0.0.0", listening_port)

    def test_free_block_skips_busy(self, listening_port):
        assert find_free_block("0.0.0.0", listening_port) > listening_port

    def test_primary_ipv4(self):
        import ipaddress
        address = primary_ipv4()
        assert address is None or (ipaddress.IPv4Address(address) and not address.startswith("127."))

    def test_free_port(self):
        port = find_free_block("127.0.0.1", 20000)
        assert port is not None and is_port_free("127.0.0.1", port)


def _serve(handler_body: bytes, status: int = 200):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(status)
            self.end_headers()
            self.wfile.write(handler_body)

        def log_message(self, *args):
            pass
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


class TestHealth:
    def test_ok(self):
        server = _serve(json.dumps({"data": [{"id": "a", "path": "/a"}]}).encode())
        result = check_health(f"http://127.0.0.1:{server.server_port}")
        server.shutdown()
        assert result.ok and result.ids == ["a"] and "1 caso carregado" in result.message

    def test_http_error(self):
        server = _serve(b"x", 500)
        result = check_health(f"http://127.0.0.1:{server.server_port}")
        server.shutdown()
        assert not result.ok and "500" in result.message

    def test_bad_json(self):
        server = _serve(b"<html>")
        result = check_health(f"http://127.0.0.1:{server.server_port}")
        server.shutdown()
        assert not result.ok and "JSON" in result.message

    def test_down(self):
        port = find_free_block("127.0.0.1", 21000)
        result = check_health(f"http://127.0.0.1:{port}", timeout=1)
        assert not result.ok and "não respondeu" in result.message


class TestServerProcess:
    def _run(self, code: str):
        lines, exits, done = [], [], threading.Event()
        process = ServerProcess(lines.append, lambda c, r: (exits.append((c, r)), done.set()))
        process.start([sys.executable, "-c", code], cwd=".")
        return process, lines, exits, done

    def test_streams_lines_and_exit_code(self):
        code = ("import sys;sys.stdout.buffer.write('olá\\n'.encode('utf-8'));sys.stdout.flush();"
                "sys.stderr.write('err\\n');sys.stderr.flush();sys.exit(3)")
        process, lines, exits, done = self._run(code)
        assert done.wait(10)
        assert lines == ["olá", "err"] and exits == [(3, False)]
        assert process.snapshot() == ["olá", "err"]

    def test_decode_utf8_and_code_page(self):
        from iped_launcher.services.server_process import decode_line
        assert decode_line("ação\r\n".encode("utf-8")) == "ação"
        assert "a" in decode_line("ação\n".encode("cp1252")) and "\n" not in decode_line(b"x\n")

    def test_stop(self):
        process, lines, exits, done = self._run("import time;print('up', flush=True);time.sleep(60)")
        time.sleep(0.5)
        assert process.is_running
        process.stop()
        assert done.wait(10)
        assert exits[0][1] is True and not process.is_running

    def test_missing_executable(self):
        process = ServerProcess(lambda l: None, lambda c, r: None)
        with pytest.raises(OSError):
            process.start(["/nonexistent/java"], cwd=".")


class TestJavaLocator:
    def test_probe(self):
        def runner(cmd, **kw):
            return subprocess.CompletedProcess(cmd, 0, "", 'openjdk version "11.0.13" 2021-10-19')
        cand = probe_java("x", JavaOrigin.SYSTEM, runner)
        assert cand.major == 11 and cand.version_text == "11.0.13"

    def test_probe_failure(self):
        def runner(cmd, **kw):
            raise OSError("boom")
        assert probe_java("x", JavaOrigin.SYSTEM, runner).major is None

    def test_candidates_priority_and_dedup(self, tmp_path):
        iped_java = tmp_path / "iped" / "jre" / "bin" / "java"
        iped_java.parent.mkdir(parents=True)
        iped_java.write_text("")
        home_java = tmp_path / "home" / "bin" / ("java.exe" if sys.platform == "win32" else "java")
        home_java.parent.mkdir(parents=True)
        home_java.write_text("")
        result = candidate_paths(tmp_path / "iped", env={"JAVA_HOME": str(tmp_path / "home")},
                                 which=lambda *a, **k: str(home_java), installed=lambda: [])
        assert [o for _, o in result] == [JavaOrigin.IPED, JavaOrigin.JAVA_HOME]

    def test_real_java_if_present(self):
        best, probed = find_java(None)
        if probed:
            assert any(c.major for c in probed)


class TestJarLocator:
    def test_find_and_rank(self, tmp_path):
        old = make_jar(tmp_path / "iped-4.1.4" / "lib" / "iped-webapi.jar", "4.1.4")
        new = make_jar(tmp_path / "iped-4.2.0" / "lib" / "iped-webapi.jar", "4.2.0")
        case = make_case(tmp_path / "casos", "c1", "4.3.0")
        in_case = case / "iped" / "lib" / "iped-webapi.jar"
        found = find_in_default([str(tmp_path)])
        assert found == [str(new), str(old), str(in_case)]
        assert is_inside_case(str(in_case)) and not is_inside_case(str(new))

    def test_missing_root(self, tmp_path):
        assert find_in_default([str(tmp_path / "none")]) == []

    def test_scan_cancel(self, tmp_path):
        make_jar(tmp_path / "a" / "lib" / "iped-webapi.jar")
        cancel = threading.Event()
        cancel.set()
        assert scan_drives(cancel, drives=[str(tmp_path)]) == []
        assert len(scan_drives(threading.Event(), drives=[str(tmp_path)])) == 1

    def test_rank_dedup(self):
        assert rank_jars(["a", "a"]) == ["a"]


class TestInstaller:
    def test_success_codes(self):
        assert is_success_code(0)
        assert is_success_code(-1978335189)
        assert is_success_code(0x8A150061)
        assert not is_success_code(1)

    def test_no_winget(self):
        result = JavaInstaller(which=lambda name: None).install()
        assert result.status is InstallStatus.NO_WINGET

    def test_elevated_flow(self):
        calls = []
        installer = JavaInstaller(which=lambda n: "winget.exe", is_admin=lambda: False,
                                  run_elevated=lambda f, a: calls.append((f, a)) or 0)
        assert installer.install().status is InstallStatus.SUCCESS
        assert calls[0][0] == "winget.exe" and "EclipseAdoptium.Temurin.11.JDK" in calls[0][1]

    def test_cancelled(self):
        def deny(f, a):
            raise elevation.ElevationCancelled()
        installer = JavaInstaller(which=lambda n: "w", is_admin=lambda: False, run_elevated=deny)
        assert installer.install().status is InstallStatus.CANCELLED

    def test_admin_runs_directly(self):
        installer = JavaInstaller(which=lambda n: "w", is_admin=lambda: True,
                                  runner=lambda *a, **k: subprocess.CompletedProcess(a, 5))
        result = installer.install()
        assert result.status is InstallStatus.FAILED and "0x5" in result.message


def test_summarize():
    ok_a, ok_b = HealthResult(True, ["a"]), HealthResult(True, ["b", "c"])
    assert summarize([ok_a], 2).ok is None
    full = summarize([ok_a, ok_b], 2)
    assert full.ok is True and full.ids == ["a", "b", "c"] and "3 casos" in full.text
    bad = summarize([ok_a, HealthResult(False, message="x")], 2)
    assert bad.ok is False and bad.text == "x"
