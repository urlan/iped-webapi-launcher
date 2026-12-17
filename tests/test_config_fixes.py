"""Tests for configuration-only automatic fixes (SPEC FIX-03)."""
from iped_launcher.domain.config_fixes import (
    enable_per_version,
    increase_memory,
    remove_case,
    rename_duplicates,
    reset_memory,
    use_any_host,
    use_port,
)
from iped_launcher.domain.models import AppConfig, CaseSource, NetworkSettings


def test_use_port_switches_to_manual_keeping_host():
    config = use_port(AppConfig(), 8081)
    assert config.network == NetworkSettings(False, "0.0.0.0", 8081)
    manual = AppConfig(network=NetworkSettings(False, "10.0.0.2", 80))
    assert use_port(manual, 81).network == NetworkSettings(False, "10.0.0.2", 81)


def test_use_any_host():
    config = use_any_host(AppConfig(network=NetworkSettings(False, "10.0.0.2", 80)))
    assert config.network.host == "0.0.0.0"


def test_remove_case_by_folder_or_inner_path():
    config = AppConfig(cases=[CaseSource("a", r"D:\Casos\A"), CaseSource("b", r"D:\Casos\B")])
    assert [c.id for c in remove_case(config, r"d:/casos/a").cases] == ["b"]
    assert [c.id for c in remove_case(config, r"D:\Casos\B\iped\index").cases] == ["a"]
    assert len(remove_case(config, r"D:\Casos\AB").cases) == 2


def test_rename_duplicates():
    config = AppConfig(cases=[CaseSource("a", "/1"), CaseSource("a", "/2"), CaseSource("Caso X", "/3")])
    assert [c.id for c in rename_duplicates(config).cases] == ["a", "a-2", "caso-x"]


def test_memory():
    assert increase_memory(AppConfig(), 16000).xmx_mb == 8000
    assert increase_memory(AppConfig(xmx_mb=8000), 16000).xmx_mb == 12000
    assert increase_memory(AppConfig(), None).xmx_mb == 4096
    assert increase_memory(AppConfig(), 1000).xmx_mb == 1024
    assert reset_memory(AppConfig(xmx_mb=5)).xmx_mb == 0


def test_per_version():
    assert enable_per_version(AppConfig()).per_version_servers
