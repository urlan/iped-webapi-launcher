"""Health check of a running web API: GET /sources (SPEC RUN-06, RUN-08)."""
import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import List

_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


@dataclass(frozen=True)
class HealthResult:
    """Outcome of one health check."""

    ok: bool
    ids: List[str] = field(default_factory=list)
    message: str = ""


def _parse_ids(body: bytes) -> List[str]:
    data = json.loads(body.decode("utf-8"))
    items = data.get("data", []) if isinstance(data, dict) else []
    return [str(item.get("id")) for item in items if isinstance(item, dict)]


def check_health(base_url: str, timeout: float = 3.0, opener=_OPENER) -> HealthResult:
    """Ask the API for its sources and report what it answered."""
    try:
        with opener.open(f"{base_url}/sources", timeout=timeout) as response:
            ids = _parse_ids(response.read())
    except urllib.error.HTTPError as exc:
        return HealthResult(False, message=f"A API respondeu com erro HTTP {exc.code}.")
    except (urllib.error.URLError, OSError) as exc:
        return HealthResult(False, message=f"A API não respondeu ({_reason(exc)}).")
    except (ValueError, AttributeError):
        return HealthResult(False, message="A API respondeu, mas a resposta não é o JSON esperado.")
    return HealthResult(True, ids, f"API respondeu — {_count(len(ids))}")


def _reason(exc: Exception) -> str:
    return str(getattr(exc, "reason", exc))


def _count(n: int) -> str:
    return "1 caso carregado" if n == 1 else f"{n} casos carregados"


@dataclass(frozen=True)
class HealthSummary:
    """Combined result of every server: ok True/False, or None while waiting."""

    ok: object
    text: str
    ids: List[str] = field(default_factory=list)


def summarize(results: List[HealthResult], expected: int) -> HealthSummary:
    """Combine the health of all servers of the run."""
    failed = [r for r in results if not r.ok]
    if failed:
        return HealthSummary(False, failed[0].message)
    if len(results) < expected:
        return HealthSummary(None, "Aguardando a API responder…")
    ids = [i for r in results for i in r.ids]
    return HealthSummary(True, f"API respondeu — {_count(len(ids))}", ids)
