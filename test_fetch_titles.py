"""Offline tests using a local HTTP server (no internet needed)."""
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from fetch_titles import extract_title, fetch_titles


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/slow":
            time.sleep(3)
        if self.path == "/404":
            self.send_error(404)
            return
        body = {"/ok": b"<html><head><title>\n  Hello &amp; welcome </title></head>",
                "/none": b"<html><body>no title</body></html>"}.get(self.path, b"<title>slow</title>")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            pass

    def log_message(self, *a):
        pass


@pytest.fixture(scope="module")
def base():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_port}"
    srv.shutdown()


def test_extract_title_handles_whitespace_and_entities():
    assert extract_title(b"<TITLE>\n a &amp;  b </TITLE>") == "a & b"
    assert extract_title(b"<p>none</p>") is None


def test_failures_are_isolated_and_order_preserved(base):
    urls = [base + "/ok", base + "/404", base + "/none", "http://127.0.0.1:1/", "not a url", base + "/slow"]
    t0 = time.monotonic()
    res = fetch_titles(urls, timeout=1)
    elapsed_ms = (time.monotonic() - t0) * 1000
    assert elapsed_ms < 0.8 * sum(r["ms"] for r in res)   # ran concurrently, not serially
    assert [r["url"] for r in res] == urls
    assert res[0]["title"] == "Hello & welcome" and res[0]["error"] is None
    assert "404" in res[1]["error"] and res[1]["title"] is None
    assert res[2]["error"] == "no <title> found"
    assert all(r["error"] for r in res[3:])
    assert "timeout" in res[5]["error"]
