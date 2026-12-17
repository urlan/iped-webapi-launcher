"""Tests for command line building (RUN-02, JAR-05, NET-04)."""
from pathlib import PureWindowsPath

from iped_launcher.domain.command import (
    api_base_url,
    network_url,
    build_command,
    iped_root_from_jar,
)


def test_build_command_basic():
    cmd = build_command("java.exe", "C:/iped/lib/iped-webapi.jar", "C:/s.json", "0.0.0.0", 8080)
    assert cmd[0] == "java.exe"
    assert "-Dfile.encoding=UTF-8" in cmd
    assert cmd.index("-jar") + 1 == cmd.index("C:/iped/lib/iped-webapi.jar")
    assert cmd[-3:] == ["--sources=C:/s.json", "--host=0.0.0.0", "--port=8080"]
    assert not any(part.startswith("-Xmx") for part in cmd)


def test_build_command_with_memory():
    cmd = build_command("java", "w.jar", "s.json", "h", 1, xmx_mb=4096)
    assert "-Xmx4096m" in cmd
    assert cmd.index("-Xmx4096m") < cmd.index("-jar")


def test_iped_root_from_release_layout():
    jar = PureWindowsPath(r"C:\iped\iped-4.2.0\lib\iped-webapi.jar")
    assert iped_root_from_jar(jar) == PureWindowsPath(r"C:\iped\iped-4.2.0")


def test_iped_root_when_jar_not_in_lib():
    jar = PureWindowsPath(r"D:\tools\iped-webapi.jar")
    assert iped_root_from_jar(jar) == PureWindowsPath(r"D:\tools")


def test_api_base_url():
    assert api_base_url("0.0.0.0", 8080) == "http://127.0.0.1:8080"
    assert api_base_url("10.0.0.2", 9000) == "http://10.0.0.2:9000"
    assert api_base_url("localhost", 1) == "http://localhost:1"


def test_network_url():
    assert network_url("0.0.0.0", 8080, "10.0.0.5") == "http://10.0.0.5:8080"
    assert network_url("0.0.0.0", 8080, None) == "http://127.0.0.1:8080"
    assert network_url("192.168.1.20", 9000, "10.0.0.5") == "http://192.168.1.20:9000"
