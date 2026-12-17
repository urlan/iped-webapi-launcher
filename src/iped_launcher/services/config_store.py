"""Persistence of the launcher configuration (SPEC CAS-09, JAR-04, NFR-06)."""
import json
import os
import sys
from pathlib import Path

from ..domain.models import AppConfig, CaseSource, NetworkProfile, NetworkSettings

APP_FOLDER = "IpedWebApiLauncher"


def app_data_dir() -> Path:
    """Return %APPDATA%\\IpedWebApiLauncher (or ~/.config on other systems)."""
    if sys.platform == "win32" and os.environ.get("APPDATA"):
        base = Path(os.environ["APPDATA"])
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / APP_FOLDER


def config_to_dict(config: AppConfig) -> dict:
    """Serialize the configuration."""
    net = config.network
    return {
        "cases": [c.to_json() for c in config.cases],
        "jar_path": config.jar_path,
        "jar_manual": config.jar_manual,
        "network": {"auto": net.auto, "host": net.host, "port": net.port},
        "profiles": [{"name": p.name, "host": p.host, "port": p.port} for p in config.profiles],
        "xmx_mb": config.xmx_mb,
        "per_version_servers": config.per_version_servers,
        "theme": config.theme,
        "log_requests": config.log_requests,
    }


def _int(value, default: int) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else default


def _cases(raw) -> list:
    items = raw if isinstance(raw, list) else []
    return [CaseSource(str(i["id"]), str(i["path"])) for i in items
            if isinstance(i, dict) and "id" in i and "path" in i]


def _profiles(raw) -> list:
    items = raw if isinstance(raw, list) else []
    return [NetworkProfile(str(i["name"]), str(i["host"]), _int(i.get("port"), 8080)) for i in items
            if isinstance(i, dict) and "name" in i and "host" in i]


def _network(raw) -> NetworkSettings:
    raw = raw if isinstance(raw, dict) else {}
    default = NetworkSettings()
    return NetworkSettings(bool(raw.get("auto", True)), str(raw.get("host", default.host)),
                           _int(raw.get("port"), default.port))


def config_from_dict(data: dict) -> AppConfig:
    """Deserialize, ignoring broken or missing fields."""
    data = data if isinstance(data, dict) else {}
    return AppConfig(
        cases=_cases(data.get("cases")),
        jar_path=str(data.get("jar_path", "")),
        jar_manual=bool(data.get("jar_manual", False)),
        network=_network(data.get("network")),
        profiles=_profiles(data.get("profiles")),
        xmx_mb=max(0, _int(data.get("xmx_mb"), 0)),
        per_version_servers=bool(data.get("per_version_servers", False)),
        theme="light" if data.get("theme") == "light" else "dark",
        log_requests=bool(data.get("log_requests", True)),
    )


class ConfigStore:
    """Load and save the configuration as JSON."""

    def __init__(self, folder: Path = None):
        self.folder = Path(folder) if folder else app_data_dir()
        self.path = self.folder / "config.json"

    def load(self) -> AppConfig:
        """Return the saved configuration or defaults when absent/corrupted."""
        try:
            return config_from_dict(json.loads(self.path.read_text(encoding="utf-8")))
        except (OSError, ValueError, TypeError):
            return AppConfig()

    def save(self, config: AppConfig) -> None:
        """Write the configuration atomically."""
        self.folder.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(config_to_dict(config), indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(temp, self.path)


def write_sources_file(cases, path: Path) -> Path:
    """Write the sources.json read by iped-webapi.jar (--sources)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([c.to_json() for c in cases], indent=2, ensure_ascii=False), encoding="utf-8")
    return path
