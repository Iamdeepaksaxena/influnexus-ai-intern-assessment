"""Fetch the <title> of many URLs concurrently. One failure never affects the others.

HOW THE PROGRAM FLOWS (top to bottom):
    main()
      -> fetch_titles()      runs fetch_one() for every URL at the same time (threads), hard time limit
           -> fetch_one()    downloads ONE page, never crashes, always returns a result
                -> extract_title()   finds the text inside <title>...</title>
      -> prints the results as a JSON list

Usage: python fetch_titles.py [--timeout 5] [urls...]
Output: JSON list of {url, title | null, error | null, ms}, in the same order as the input.
"""
import argparse
import json
import re
import sys
import time
import threading            # one thread per URL, so all pages download at the same time
import urllib.error         # error types (HTTP errors, connection errors)
import urllib.request       # the actual downloading (standard library, no pip install needed)
from html import unescape   # turns "&amp;" into "&"

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
# The 10 URLs used when you don't pass your own. Includes the cases the task asks for.
DEFAULT_URLS = [
    "https://docs.python.org/3/",
    "https://www.wikipedia.org",
    "https://www.python.org",
    "https://github.com",
    "https://www.mozilla.org",
    "https://www.bbc.com",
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
    start = time.monotonic()              # remember when we began, to report "ms" at the end
    # TIMEOUT LAYER 1 (inside this function): socket timeout + this deadline stop slow
    # connections and slow trickling data. LAYER 2 is in fetch_titles() and also stops
    # slow DNS lookups, so the limit is strict.
    deadline = start + timeout            # overall time budget for this URL
    title = error = None                  # both start empty; we fill in one of them below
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
# Step C: run fetch_one() for all URLs at the same time, with a HARD time limit
# ---------------------------------------------------------------------------
def fetch_titles(urls, timeout=5.0):
    """Starts one thread per URL, all at once. Every URL gets at most `timeout`
    seconds in total (connecting, DNS lookup and reading). If a URL is still not
    finished when the time is up, it is recorded as a timeout error and we move
    on, so one stuck URL can never hold up the rest."""
    results = [None] * len(urls)                   # one slot per URL, so the output keeps the input order

    def work(i, url):
        results[i] = fetch_one(url, timeout)      # each thread fills its own slot

    # daemon=True: a stuck thread can never keep the program from exiting.
    threads = [threading.Thread(target=work, args=(i, u), daemon=True) for i, u in enumerate(urls)]
    deadline = time.monotonic() + timeout          # one shared deadline (all threads start together)
    for t in threads:
        t.start()                                  # all downloads begin now, at the same time
    for t in threads:
        t.join(max(0.0, deadline - time.monotonic()))   # wait, but never past the deadline

    for i, url in enumerate(urls):
        if results[i] is None:                     # thread didn't finish in time -> record a timeout
            results[i] = {"url": url, "title": None,
                          "error": f"timeout after {timeout}s", "ms": round(timeout * 1000)}
    return results


# ---------------------------------------------------------------------------
# Entry point: runs when you type `python fetch_titles.py`
# ---------------------------------------------------------------------------
def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("urls", nargs="*", default=DEFAULT_URLS)   # optional: your own URLs
    p.add_argument("--timeout", type=float, default=5.0, help="seconds per URL (default 5)")
    args = p.parse_args(argv)
    # Print the final result as a JSON list.
    print(json.dumps(fetch_titles(args.urls, args.timeout), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
