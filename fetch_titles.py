"""Fetch the <title> of many URLs concurrently. One failure never affects the others.

Usage: python fetch_titles.py [--timeout 5] [--workers 10] [urls...]
Output: JSON list of {url, title | null, error | null, ms}, in input order.
"""
import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from html import unescape

DEFAULT_URLS = [
    "https://example.org",
    "https://www.wikipedia.org",
    "https://www.python.org",
    "https://github.com",
    "https://www.mozilla.org",
    "https://httpbin.org/html",
    "https://news.ycombinator.com",
    "https://this-domain-does-not-exist-12345.example",   # DNS failure
    "https://httpbin.org/status/404",                      # HTTP error
    "https://httpbin.org/delay/10",                        # slow -> times out
]

MAX_BYTES = 512 * 1024  # <title> lives in <head>; never download more than this
TITLE_RE = re.compile(rb"<title[^>]*>(.*?)</title\s*>", re.I | re.S)
CHARSET_RE = re.compile(rb"charset=[\"']?([\w-]+)", re.I)


def extract_title(body, header_charset=None):
    m = TITLE_RE.search(body)
    if not m:
        return None
    cm = CHARSET_RE.search(body[:4096])
    for enc in (header_charset, cm.group(1).decode("ascii") if cm else None, "utf-8"):
        if not enc:
            continue
        try:
            text = m.group(1).decode(enc)
            break
        except (LookupError, UnicodeDecodeError):
            continue
    else:
        text = m.group(1).decode("utf-8", "replace")
    return re.sub(r"\s+", " ", unescape(text)).strip() or None


def fetch_one(url, timeout):
    """Never raises: always returns a result dict."""
    start = time.monotonic()
    deadline = start + timeout  # total budget, so a slow trickle can't hang a worker
    title = error = None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "fetch-titles/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = b""
            while len(body) < MAX_BYTES and b"</title" not in body.lower():
                if time.monotonic() > deadline:
                    raise TimeoutError(f"exceeded {timeout}s total")
                chunk = resp.read(8192)
                if not chunk:
                    break
                body += chunk
            title = extract_title(body, resp.headers.get_content_charset())
            if title is None:
                error = "no <title> found"
    except urllib.error.HTTPError as e:
        error = f"HTTP {e.code} {e.reason}"
    except urllib.error.URLError as e:
        error = f"URL error: {e.reason}"
    except TimeoutError as e:
        error = f"timeout: {e}" if str(e) else f"timeout after {timeout}s"
    except Exception as e:  # malformed URL, SSL, connection reset, etc.
        error = f"{type(e).__name__}: {e}"
    return {"url": url, "title": title, "error": error,
            "ms": round((time.monotonic() - start) * 1000)}


def fetch_titles(urls, timeout=5.0, workers=10):
    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(urls) or 1))) as pool:
        return list(pool.map(lambda u: fetch_one(u, timeout), urls))


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("urls", nargs="*", default=DEFAULT_URLS)
    p.add_argument("--timeout", type=float, default=5.0, help="seconds per URL (default 5)")
    p.add_argument("--workers", type=int, default=10)
    args = p.parse_args(argv)
    print(json.dumps(fetch_titles(args.urls, args.timeout, args.workers), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
