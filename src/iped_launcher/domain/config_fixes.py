"""Automatic corrections that only change the configuration (SPEC FIX-03)."""
from dataclasses import replace
from typing import Callable, Optional

from .case_naming import is_valid_case_id, make_unique_id, slugify
from .models import AppConfig, normalize_path

DEFAULT_XMX_MB = 4096
MIN_XMX_MB = 1024


def use_port(config: AppConfig, port: int) -> AppConfig:
    """Switch to manual mode with the given port (host is kept)."""
    host = config.network.effective_host()
    return config.with_network(auto=False, host=host, port=port)


def use_any_host(config: AppConfig) -> AppConfig:
    """Listen on every network card."""
    return config.with_network(host="0.0.0.0")


def remove_case(config: AppConfig, target: str) -> AppConfig:
    """Remove the case whose folder is target or contains target."""
    key = normalize_path(target)

    def matches(path: str) -> bool:
        case_key = normalize_path(path)
        return key == case_key or key.startswith(case_key + "/")
    return replace(config, cases=[c for c in config.cases if not matches(c.path)])


def rename_duplicates(config: AppConfig) -> AppConfig:
    """Make every id valid and unique, keeping the first occurrences."""
    used, cases = set(), []
    for case in config.cases:
        base = case.id if is_valid_case_id(case.id) else slugify(case.id)
        new_id = make_unique_id(base, used)
        used.add(new_id)
        cases.append(replace(case, id=new_id))
    return replace(config, cases=cases)


def increase_memory(config: AppConfig, total_ram_mb: Optional[int]) -> AppConfig:
    """Raise -Xmx: double the current value, limited to 75% of the RAM."""
    if not total_ram_mb:
        return replace(config, xmx_mb=max(DEFAULT_XMX_MB, config.xmx_mb * 2))
    limit = int(total_ram_mb * 0.75)
    wanted = config.xmx_mb * 2 if config.xmx_mb else total_ram_mb // 2
    return replace(config, xmx_mb=max(MIN_XMX_MB, min(wanted, limit)))


def reset_memory(config: AppConfig) -> AppConfig:
    """Let Java choose the memory."""
    return replace(config, xmx_mb=0)


def enable_per_version(config: AppConfig) -> AppConfig:
    """Start one server per IPED version."""
    return replace(config, per_version_servers=True)


ConfigFix = Callable[[AppConfig], AppConfig]
