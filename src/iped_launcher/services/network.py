"""Port and host checks (SPEC PRE-07, PRE-08)."""
import socket
from typing import Iterable, Optional

from ..domain.command import ANY_HOST, connect_host
from .system import IS_WINDOWS

MAX_PORT = 65535
SEARCH_RANGE = 200


def _can_connect(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.3):
            return True
    except OSError:
        return False


def _can_bind(host: str, port: int) -> bool:
    bind_host = "" if host in (ANY_HOST, "") else host
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if not IS_WINDOWS:
        # Same option the Java server uses on POSIX: TIME_WAIT must not count as busy.
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind((bind_host, port))
        return True
    except OSError:
        return False
    finally:
        sock.close()


def is_port_free(host: str, port: int) -> bool:
    """True when nothing listens on the port and it can be bound."""
    if _can_connect(connect_host(host), port):
        return False
    return _can_bind(host, port)


def primary_ipv4() -> Optional[str]:
    """IPv4 of the network card used by default. No packet is sent (UDP connect only)."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("192.0.2.1", 9))  # TEST-NET-1 address: only selects the route
        address = sock.getsockname()[0]
    except OSError:
        return None
    finally:
        sock.close()
    return None if address.startswith("127.") or address == "0.0.0.0" else address


def is_local_host(host: str) -> bool:
    """True if the host resolves to an address of this machine."""
    return _can_bind(host, 0)


def find_free_block(host: str, start: int, count: int = 1, exclude: Iterable[int] = ()) -> Optional[int]:
    """Return the first port p >= start such that p .. p+count-1 are free."""
    excluded = set(exclude)
    last = min(start + SEARCH_RANGE, MAX_PORT - count + 1)
    for base in range(max(1, start), last + 1):
        block = range(base, base + count)
        if excluded.isdisjoint(block) and all(is_port_free(host, p) for p in block):
            return base
    return None
