"""Tests for configuration persistence (SPEC CAS-09, JAR-04, NFR-06)."""
import json

from iped_launcher.domain.models import AppConfig, CaseSource, NetworkProfile, NetworkSettings
from iped_launcher.services.config_store import ConfigStore, config_from_dict, write_sources_file


def test_round_trip(tmp_path):
    store = ConfigStore(tmp_path)
    config = AppConfig(
        cases=[CaseSource("celular-joao", r"D:\Casos\Celular João")],
        jar_path=r"C:\iped\lib\iped-webapi.jar", jar_manual=True,
        network=NetworkSettings(False, "10.0.0.5", 9090),
        profiles=[NetworkProfile("Sala 2", "10.0.0.5", 9090)],
        xmx_mb=4096, per_version_servers=True, theme="light", log_requests=False)
    store.save(config)
    assert store.load() == config


def test_missing_file_gives_defaults(tmp_path):
    assert ConfigStore(tmp_path).load() == AppConfig()


def test_corrupted_file_gives_defaults(tmp_path):
    (tmp_path / "config.json").write_text("{broken", encoding="utf-8")
    assert ConfigStore(tmp_path).load() == AppConfig()


def test_partial_data_is_tolerated():
    config = config_from_dict({"cases": [{"id": "a"}, {"id": "b", "path": "/b"}, 5],
                               "network": {"port": "x"}, "xmx_mb": -5, "profiles": "bad"})
    assert config.cases == [CaseSource("b", "/b")]
    assert config.network.port == 8080
    assert config.xmx_mb == 0
    assert config.profiles == []


def test_sources_file(tmp_path):
    path = write_sources_file([CaseSource("a", r"D:\Ação")], tmp_path / "s" / "sources.json")
    assert json.loads(path.read_text(encoding="utf-8")) == [{"id": "a", "path": r"D:\Ação"}]


def test_unknown_theme_falls_back_to_dark():
    assert config_from_dict({"theme": "pink"}).theme == "dark"
