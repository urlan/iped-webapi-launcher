"""Command line building for iped-webapi.jar (SPEC RUN-02, JAR-05, NET-04)."""
from pathlib import PurePath
from typing import List

ANY_HOST = "0.0.0.0"
LOCAL_HOST = "127.0.0.1"


def build_command(java: str, jar: str, sources_file: str, host: str, port: int,
                  xmx_mb: int = 0) -> List[str]:
    """Return the argument list used to start the web API."""
    command = [java, "-Dfile.encoding=UTF-8", "-Dsun.stdout.encoding=UTF-8",
               "-Dsun.stderr.encoding=UTF-8"]
    if xmx_mb > 0:
        command.append(f"-Xmx{xmx_mb}m")
    command += ["-jar", str(jar), f"--sources={sources_file}", f"--host={host}", f"--port={port}"]
    return command


def iped_root_from_jar(jar: PurePath) -> PurePath:
    """Return the IPED root folder (parent of 'lib' in the release layout)."""
    parent = jar.parent
    return parent.parent if parent.name.lower() == "lib" else parent


def connect_host(host: str) -> str:
    """Host a client uses to reach the server."""
    return LOCAL_HOST if host in (ANY_HOST, "") else host


def network_url(host: str, port: int, lan_ip: str = None) -> str:
    """Address other computers use: the machine IP when listening on every card (0.0.0.0)."""
    if host in (ANY_HOST, ""):
        return f"http://{lan_ip or LOCAL_HOST}:{port}"
    return f"http://{host}:{port}"


def api_base_url(host: str, port: int) -> str:
    """Base URL of the API, reachable from this machine."""
    return f"http://{connect_host(host)}:{port}"
