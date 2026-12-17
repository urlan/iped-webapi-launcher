"""HTTP pass-through proxy that records every request sent to iped-webapi.jar.

The jar listens on 127.0.0.1:<internal port>; the proxy listens on the host and
port chosen by the user and forwards each request, streaming the response.
"""
import http.client
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable, Optional

from ..domain.requests_log import RequestRecord
from .system import IS_WINDOWS

CHUNK = 64 * 1024
UPSTREAM_TIMEOUT = 600
#: Methods safe to resend when a reused upstream connection was closed by the jar.
_RETRY_METHODS = {"GET", "HEAD", "OPTIONS", "PUT", "DELETE"}
#: Errors that mean "the kept-alive upstream connection was closed meanwhile".
_STALE = (http.client.RemoteDisconnected, ConnectionResetError, ConnectionAbortedError, BrokenPipeError)
_HOP_BY_HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailers",
               "transfer-encoding", "upgrade", "proxy-connection"}

RequestCallback = Callable[[RequestRecord], None]


def free_local_port() -> int:
    """A free TCP port on 127.0.0.1 chosen by the operating system."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    # On Windows SO_REUSEADDR would let two programs share the port: keep it off there.
    allow_reuse_address = not IS_WINDOWS

    def __init__(self, address, target: tuple, on_request: RequestCallback):
        self.target, self.on_request = target, on_request
        super().__init__(address, _Handler)


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: _Server

    _upstream: Optional[http.client.HTTPConnection] = None

    def log_message(self, *args) -> None:
        """Silence the default stderr logging (the record goes to the launcher log)."""

    def finish(self) -> None:
        """Close the kept-alive upstream connection with the client's one."""
        self._close_upstream()
        super().finish()

    def _close_upstream(self) -> None:
        if self._upstream is not None:
            self._upstream.close()
            self._upstream = None

    def _forward(self) -> None:
        started = time.time()
        self._status, self._size, self._headers_sent, error = 502, 0, False, ""
        try:
            self._relay(self._read_body())
        except (ConnectionError, socket.timeout, OSError, http.client.HTTPException, ValueError) as exc:
            error = type(exc).__name__
            self.close_connection = True
            self._close_upstream()
            if not self._headers_sent:
                self._send_bad_gateway()
        finally:
            self.server.on_request(RequestRecord(
                time.strftime("%H:%M:%S"), self.client_address[0], self.command, self.path,
                self._status, self._size, int((time.time() - started) * 1000), error))

    def _read_body(self) -> Optional[bytes]:
        if "chunked" in self.headers.get("Transfer-Encoding", "").lower():
            return self._read_chunked()
        length = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(length) if length > 0 else None

    def _read_chunked(self) -> bytes:
        parts = []
        while True:
            size = int(self.rfile.readline().split(b";")[0].strip() or b"0", 16)
            if size == 0:
                self.rfile.readline()
                return b"".join(parts)
            parts.append(self.rfile.read(size))
            self.rfile.readline()

    def _request_headers(self) -> dict:
        headers = {k: v for k, v in self.headers.items() if k.lower() not in _HOP_BY_HOP}
        headers["X-Forwarded-For"] = self.client_address[0]
        return headers

    def _relay(self, body: Optional[bytes]) -> None:
        """Forward on ONE upstream connection kept for this client connection.

        A new connection per request ran Windows out of local ports under
        load (about 300 requests/s, each port held about 2 minutes after
        closing): every local connection on the machine then failed for
        a while, the MCP servers included. The connection is reused while
        the client keeps its own; a reused one that the jar closed
        meanwhile is reopened once for methods safe to resend.
        """
        headers = self._request_headers()
        if body is not None:
            headers["Content-Length"] = str(len(body))
        reused = self._upstream is not None
        try:
            response = self._send_upstream(body, headers)
        except _STALE:
            self._close_upstream()
            if not reused or self.command not in _RETRY_METHODS:
                raise
            response = self._send_upstream(body, headers)
        self._send_response(response)
        if response.will_close:
            self._close_upstream()

    def _send_upstream(self, body: Optional[bytes], headers: dict) -> http.client.HTTPResponse:
        if self._upstream is None:
            host, port = self.server.target
            self._upstream = http.client.HTTPConnection(host, port, timeout=UPSTREAM_TIMEOUT)
        self._upstream.request(self.command, self.path, body=body, headers=headers)
        return self._upstream.getresponse()

    def _send_response(self, response: http.client.HTTPResponse) -> None:
        length = response.getheader("Content-Length")
        chunked = length is None and self.command != "HEAD" and response.status not in (204, 304)
        self.send_response(response.status, response.reason)
        for key, value in response.getheaders():
            if key.lower() not in _HOP_BY_HOP:
                self.send_header(key, value)
        if chunked:
            self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        self._status, self._headers_sent = response.status, True
        self._copy_body(response, chunked)

    def _copy_body(self, response, chunked: bool) -> None:
        while True:
            data = response.read(CHUNK)
            if not data:
                break
            self._size += len(data)
            self.wfile.write(b"%x\r\n%s\r\n" % (len(data), data) if chunked else data)
        if chunked:
            self.wfile.write(b"0\r\n\r\n")

    def _send_bad_gateway(self) -> None:
        body = b'{"error":"iped-webapi.jar did not answer"}'
        try:
            self.send_response(502)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except OSError:
            pass

    do_GET = do_POST = do_PUT = do_DELETE = do_HEAD = do_OPTIONS = do_PATCH = _forward


class RequestProxy:
    """Listens on (host, port) and forwards to 127.0.0.1:target_port."""

    def __init__(self, host: str, port: int, target_port: int, on_request: RequestCallback):
        bind_host = "" if host in ("0.0.0.0", "") else host
        self._server = _Server((bind_host, port), ("127.0.0.1", target_port), on_request)
        self._thread: Optional[threading.Thread] = None

    def start(self) -> None:
        """Serve in a background thread."""
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """Stop serving and release the port."""
        self._server.shutdown()
        self._server.server_close()
