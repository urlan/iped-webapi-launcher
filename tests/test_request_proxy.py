"""Tests for the request-logging proxy and the log line format."""
import http.client
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from iped_launcher.domain.requests_log import RequestRecord, format_request, human_size
from iped_launcher.services.request_proxy import RequestProxy, free_local_port

BIG = b"x" * (3 * 1024 * 1024 + 7)


class Upstream(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def _send(self, status, body, chunked=False, ctype="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        if chunked:
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            for i in range(0, len(body), 1000):
                part = body[i:i + 1000]
                self.wfile.write(b"%x\r\n%s\r\n" % (len(part), part))
            self.wfile.write(b"0\r\n\r\n")
            return
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/big"):
            return self._send(200, BIG, ctype="application/octet-stream")
        if self.path.startswith("/chunked"):
            return self._send(200, b"abc" * 5000, chunked=True)
        if self.path.startswith("/missing"):
            return self._send(404, b'{"error":"no"}')
        if self.path.startswith("/close"):
            self.close_connection = True
        info = {"path": self.path, "xff": self.headers.get("X-Forwarded-For"),
                "peer": self.client_address[1]}
        return self._send(200, json.dumps(info).encode())

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        return self._send(201, body)


@pytest.fixture
def setup():
    upstream = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
    threading.Thread(target=upstream.serve_forever, daemon=True).start()
    records = []
    port = free_local_port()
    proxy = RequestProxy("127.0.0.1", port, upstream.server_address[1], records.append)
    proxy.start()
    yield port, records
    proxy.stop()
    upstream.shutdown()


def last(records, count=1, timeout=5.0):
    """The record is written right after the answer is sent: wait for it."""
    import time
    end = time.time() + timeout
    while len(records) < count and time.time() < end:
        time.sleep(0.01)
    return records[-1]


def request(port, method, path, body=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    conn.request(method, path, body=body)
    response = conn.getresponse()
    data = response.read()
    conn.close()
    return response.status, data


def test_get_with_query_is_forwarded_and_logged(setup):
    port, records = setup
    status, data = request(port, "GET", "/search?q=pix&rows=10")
    info = json.loads(data)
    assert status == 200 and info["path"] == "/search?q=pix&rows=10" and info["xff"] == "127.0.0.1"
    record = last(records)
    assert (record.method, record.target, record.status) == ("GET", "/search?q=pix&rows=10", 200)
    assert record.size == len(data) and record.client == "127.0.0.1"


def test_post_body(setup):
    port, records = setup
    status, data = request(port, "POST", "/bookmarks", body=b'{"name":"x"}')
    assert status == 201 and data == b'{"name":"x"}'
    record = last(records)
    assert record.method == "POST" and record.status == 201


def test_large_and_chunked_responses_are_complete(setup):
    port, records = setup
    assert request(port, "GET", "/big")[1] == BIG
    assert last(records).size == len(BIG)
    assert request(port, "GET", "/chunked")[1] == b"abc" * 5000


def test_error_status_passes_through(setup):
    port, records = setup
    assert request(port, "GET", "/missing")[0] == 404
    assert last(records).status == 404


def test_keep_alive_connection_reused(setup):
    port, records = setup
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    for _ in range(3):
        conn.request("GET", "/sources")
        assert conn.getresponse().read()
    conn.close()
    last(records, 3)
    assert len(records) == 3


def _peers(port, paths):
    """Upstream client ports seen by the jar for requests on ONE client connection."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    peers = []
    for path in paths:
        conn.request("GET", path)
        peers.append(json.loads(conn.getresponse().read())["peer"])
    conn.close()
    return peers


def test_upstream_connection_is_reused(setup):
    """One upstream connection per client connection, not one per request."""
    port, records = setup
    peers = _peers(port, ["/sources"] * 20)
    assert len(set(peers)) == 1
    last(records, 20)
    assert [r.status for r in records] == [200] * 20


def test_upstream_closed_by_jar_is_reopened(setup):
    """When the jar closes the connection, the next request opens a new one."""
    port, records = setup
    peers = _peers(port, ["/a", "/close", "/b", "/c"])
    assert peers[0] == peers[1] and peers[2] == peers[3] and peers[1] != peers[2]
    last(records, 4)
    assert all(r.status == 200 for r in records)


def test_upstream_down_gives_502():
    records = []
    port = free_local_port()
    proxy = RequestProxy("127.0.0.1", port, free_local_port(), records.append)
    proxy.start()
    try:
        assert request(port, "GET", "/sources")[0] == 502
        record = last(records)
        assert record.status == 502 and record.error
    finally:
        proxy.stop()


def test_busy_port_raises():
    import socket
    blocker = socket.socket()
    blocker.bind(("127.0.0.1", 0))
    blocker.listen(1)
    try:
        with pytest.raises(OSError):
            RequestProxy("127.0.0.1", blocker.getsockname()[1], 1, lambda r: None)
    finally:
        blocker.close()


def test_format_request():
    line = format_request(RequestRecord("14:52:03", "10.0.0.15", "GET", "/search?q=pix", 200, 12288, 35))
    assert line == "14:52:03  GET /search?q=pix  →  200  (35 ms, 12.0 KB)  de 10.0.0.15"
    failed = format_request(RequestRecord("t", "c", "GET", "/x" * 200, 502, 0, 1, "ConnectionRefusedError"))
    assert "502 ConnectionRefusedError" in failed and "…" in failed


def test_human_size():
    assert human_size(512) == "512 B"
    assert human_size(1536) == "1.5 KB"
    assert human_size(5 * 1024 ** 3) == "5.0 GB"
