"""Fetch the <title> of many URLs concurrently. One failure never affects the others.

HOW THE PROGRAM FLOWS (top to bottom):
    main()
      -> fetch_titles()      runs fetch_one() for every URL at the same time (threads)
           -> fetch_one()    downloads ONE page, never crashes, always returns a result
                -> extract_title()   finds the text inside <title>...</title>
      -> prints the results as a JSON list

Usage: python fetch_titles.py [--timeout 5] [--workers 10] [urls...]
Output: JSON list of {url, title | null, error | null, ms}, in the same order as the input.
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

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
# The 10 URLs used when you don't pass your own. Includes the cases the task asks for.
DEFAULT_URLS = [
    "https://example.org",
    "https://www.wikipedia.org",
    "https://www.python.org",
    "https://github.com",
    "https://www.mozilla.org",
    "https://httpbin.org/html",
    "https://news.ycombinator.com",
    "https://this-domain-does-not-exist-12345.example",   # does not exist -> DNS error
    "https://httpbin.org/status/404",                      # page not found -> HTTP error
    "https://httpbin.org/delay/10",                        # slow (10s) -> will time out
]

# The <title> is near the top of a page, so never download more than this much.
MAX_BYTES = 512 * 1024

# Regex patterns (work on raw bytes):
TITLE_RE = re.compile(rb"<title[^>]*>(.*?)</title\s*>", re.I | re.S)   # grabs text between <title> tags
CHARSET_RE = re.compile(rb"charset=[\"']?([\w-]+)", re.I)             # finds e.g. charset=utf-8 in the HTML


# ---------------------------------------------------------------------------
# Step A: pull the title text out of the downloaded page
# ---------------------------------------------------------------------------
def extract_title(body, header_charset=None):
    """Find the title in the raw page bytes and return it as clean text, or None if there is no title."""
    m = TITLE_RE.search(body)
    if not m:
        return None                       # page has no <title> tag

    # Work out the text encoding: try the one the server declared, then the one in
    # the HTML, then fall back to utf-8.
    cm = CHARSET_RE.search(body[:4096])
    for enc in (header_charset, cm.group(1).decode("ascii") if cm else None, "utf-8"):
        if not enc:
            continue
        try:
            text = m.group(1).decode(enc)
            break
        except (LookupError, UnicodeDecodeError):
            continue                      # that encoding didn't work, try the next
    else:
        text = m.group(1).decode("utf-8", "replace")   # last resort: replace bad characters

    # Clean up: turn "&amp;" into "&", collapse line breaks/extra spaces, trim the ends.
    return re.sub(r"\s+", " ", unescape(text)).strip() or None


# ---------------------------------------------------------------------------
# Step B: fetch ONE url. This function must never raise an error, so that a bad
# URL can't stop the others. Every problem is caught and stored in "error".
# ---------------------------------------------------------------------------
def fetch_one(url, timeout):
    """Returns {"url", "title", "error", "ms"}. Exactly one of title/error is None (normally)."""
    start = time.monotonic()
    deadline = start + timeout            # overall time budget for this URL
    title = error = None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "fetch-titles/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:   # timeout covers connecting and each wait for data
            body = b""
            # Read the page in small chunks, and stop as soon as </title> has arrived.
            while len(body) < MAX_BYTES and b"</title" not in body.lower():
                if time.monotonic() > deadline:
                    # A server sending data very slowly could otherwise keep us here forever.
                    raise TimeoutError(f"exceeded {timeout}s total")
                chunk = resp.read(8192)
                if not chunk:
                    break                 # end of page
                body += chunk
            title = extract_title(body, resp.headers.get_content_charset())
            if title is None:
                error = "no <title> found"

    # Each kind of failure becomes a readable message instead of crashing:
    except urllib.error.HTTPError as e:   # server replied with an error code, e.g. 404
        error = f"HTTP {e.code} {e.reason}"
    except urllib.error.URLError as e:    # could not connect: dead domain, no internet, timeout while connecting
        error = f"URL error: {e.reason}"
    except TimeoutError as e:             # too slow
        error = f"timeout: {e}" if str(e) else f"timeout after {timeout}s"
    except Exception as e:                # anything else: bad URL text, SSL problem, connection reset...
        error = f"{type(e).__name__}: {e}"

    return {"url": url, "title": title, "error": error,
            "ms": round((time.monotonic() - start) * 1000)}   # time taken in milliseconds


# ---------------------------------------------------------------------------
# Step C: run fetch_one() for all URLs at the same time
# ---------------------------------------------------------------------------
def fetch_titles(urls, timeout=5.0, workers=10):
    """Concurrent version. `workers` = how many URLs are fetched at once."""
    with ThreadPoolExecutor(max_workers=max(1, min(workers, len(urls) or 1))) as pool:
        # pool.map keeps the results in the same order as the input URLs.
        return list(pool.map(lambda u: fetch_one(u, timeout), urls))


# ---------------------------------------------------------------------------
# Entry point: runs when you type `python fetch_titles.py`
# ---------------------------------------------------------------------------
def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("urls", nargs="*", default=DEFAULT_URLS)   # optional: your own URLs
    p.add_argument("--timeout", type=float, default=5.0, help="seconds per URL (default 5)")
    p.add_argument("--workers", type=int, default=10)
    args = p.parse_args(argv)
    # Print the final result as a JSON list.
    print(json.dumps(fetch_titles(args.urls, args.timeout, args.workers), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
