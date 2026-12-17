"""Validation rules for network settings and case ids (SPEC NET-03, PRE-03)."""
import ipaddress
import re
from collections import Counter
from typing import Iterable, List

from .case_naming import is_valid_case_id
from .models import CaseSource

_HOSTNAME_LABEL = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9-]{0,61}[A-Za-z0-9])?$")
_LOOKS_LIKE_IPV4 = re.compile(r"^[0-9.]+$")


def is_valid_host(host: str) -> bool:
    """Accept IPv4 addresses and DNS host names."""
    host = (host or "").strip()
    if not host:
        return False
    if _LOOKS_LIKE_IPV4.match(host):
        return _is_ipv4(host)
    return all(_HOSTNAME_LABEL.match(label) for label in host.split("."))


def _is_ipv4(host: str) -> bool:
    try:
        ipaddress.IPv4Address(host)
        return True
    except ValueError:
        return False


def is_valid_port(port) -> bool:
    """Accept integers from 1 to 65535."""
    return isinstance(port, int) and not isinstance(port, bool) and 1 <= port <= 65535


def find_id_problems(cases: Iterable[CaseSource]) -> List[str]:
    """Return one message per invalid or duplicated id."""
    cases = list(cases)
    problems = [f"Nome inválido: '{c.id}'" for c in cases if not is_valid_case_id(c.id)]
    counts = Counter(c.id for c in cases)
    problems += [f"Nome repetido: '{cid}'" for cid, n in counts.items() if n > 1]
    return problems
