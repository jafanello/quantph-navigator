"""Polite HTTP access to arXiv.

Rules followed (arXiv API terms of use and robots.txt, read 2026-12-11):
- one connection, at most one request every 3 s to the API/RSS hosts;
- arxiv.org pages (the HTML full text) honour robots.txt ``Crawl-delay: 15``;
- a 403 is never retried;
- descriptive user agent with no personal details.

The time of the last request is kept in a file so that separate script
invocations share the same limit.
"""

from __future__ import annotations

import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

USER_AGENT = "quantph-navigator/0.1 (daily quant-ph triage tool)"

ROOT = Path(__file__).resolve().parent.parent
# Temporary working files (listings, downloaded full text, model output).
# Set QPN_WORK to keep them outside a cloud-synced folder.
WORK = Path(os.environ.get("QPN_WORK") or ROOT / "work")
_STAMP = WORK / ".last_request"

# Seconds between requests, by host. The wait is global (one clock for all
# hosts) because the terms apply to the client as a whole.
MIN_INTERVAL = {"arxiv.org": 15.0}
DEFAULT_INTERVAL = 3.0


class Forbidden(RuntimeError):
    """arXiv answered 403. Stop: repeated requests are treated as an attack."""


def _wait(host: str) -> None:
    interval = MIN_INTERVAL.get(host, DEFAULT_INTERVAL)
    try:
        last = float(_STAMP.read_text())
    except (OSError, ValueError):
        last = 0.0
    delay = last + interval - time.time()
    if delay > 0:
        time.sleep(delay)


def _stamp() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    _STAMP.write_text(str(time.time()))


def fetch(url: str, *, retries: int = 3, timeout: float = 60.0) -> tuple[int, bytes]:
    """GET ``url``. Returns (status, body). 404 is returned, not raised."""
    host = urlparse(url).hostname or ""
    backoff = 10.0
    for attempt in range(retries + 1):
        _wait(host)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read()
                _stamp()
                return resp.status, body
        except urllib.error.HTTPError as err:
            _stamp()
            if err.code == 403:
                raise Forbidden(url) from err
            if err.code == 404:
                return 404, b""
            if err.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(backoff)
                backoff *= 2
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            _stamp()
            if attempt < retries:
                time.sleep(backoff)
                backoff *= 2
                continue
            raise
    raise RuntimeError("unreachable")
