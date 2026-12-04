"""Local demo UI. Runs the real score.py / fetch_titles.py. Usage: python ui_server.py  ->  http://localhost:8000"""
import json
import csv
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import score
import fetch_titles

ROOT = Path(__file__).parent


def score_payload(today):
    with open(ROOT / "leads.csv", newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    kept, dropped = [], []
    for r in rows:
        if score.is_valid(r, today):
            kept.append({**r, "score": score.score_row(r, today)})
        else:
            sd = score.parse_date(r.get("signal_date"))
            reason = "no website" if not (r.get("website") or "").strip() else \
                     "signal_date in the future" if sd and sd > today else "unreadable date"
            dropped.append({**r, "reason": reason})
    kept.sort(key=lambda r: (-r["score"], r["company"]))
    return {"today": today.isoformat(), "kept": kept, "dropped": dropped}


class H(BaseHTTPRequestHandler):
    def _json(self, obj, code=200):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/api/score":
            q = parse_qs(u.query)
            try:
                today = date.fromisoformat(q.get("today", ["2026-12-04"])[0])
            except ValueError:
                return self._json({"error": "bad date"}, 400)
            return self._json(score_payload(today))
        if u.path == "/api/default_urls":
            return self._json(fetch_titles.DEFAULT_URLS)
        html = (ROOT / "ui" / "index.html").read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html)))
        self.end_headers()
        self.wfile.write(html)

    def do_POST(self):
        if self.path != "/api/titles":
            return self._json({"error": "not found"}, 404)
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        urls = [u.strip() for u in body.get("urls", []) if u.strip()][:25]
        timeout = min(max(float(body.get("timeout", 5)), 0.5), 15)
        self._json(fetch_titles.fetch_titles(urls, timeout))

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("Open http://localhost:8000  (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", 8000), H).serve_forever()
