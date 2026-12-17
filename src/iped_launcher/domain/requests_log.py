"""Formatting of HTTP requests that pass through the launcher proxy."""
from dataclasses import dataclass

MAX_TARGET = 160


@dataclass(frozen=True)
class RequestRecord:
    """One request answered by the API."""

    time: str
    client: str
    method: str
    target: str
    status: int
    size: int
    millis: int
    error: str = ""


def human_size(size: int) -> str:
    """1536 -> '1.5 KB'."""
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{size} B"


def short_target(target: str) -> str:
    """Path and query, cut when very long."""
    return target if len(target) <= MAX_TARGET else target[:MAX_TARGET - 1] + "…"


def format_request(record: RequestRecord) -> str:
    """Log line: '14:52:03  GET /search?q=pix  →  200  (35 ms, 12.0 KB)  de 10.0.0.15'."""
    result = f"{record.status}" + (f" {record.error}" if record.error else "")
    return (f"{record.time}  {record.method} {short_target(record.target)}  →  {result}  "
            f"({record.millis} ms, {human_size(record.size)})  de {record.client}")
