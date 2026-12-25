"""Fetch pages, read-only and paced. Not a command: import it.

Everything goes through curl, only over http(s), one request at a time per
site. `fetch` returns the page text as a string that also knows its HTTP
status, so "the site is down" and "the site has no results" can be told apart.
"""
import subprocess
import threading
import time
import urllib.parse
import urllib.robotparser

UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
PAUSE = 0.4            # seconds between requests to a site
SLOW = {"euraxess.ec.europa.eu": 1.2}  # sites that ask for more room
MAX_BYTES = 12_000_000
_MARK = "\n@@status:"
_local = threading.local()


class Page(str):
    """Page text with `.status` (HTTP code, 0 when the request failed)."""
    status = 0

    @property
    def ok(self):
        return 200 <= self.status < 300 and bool(self.strip())


def _host(url):
    return url.split("/")[2].lower() if url.count("/") >= 2 else ""


def failures(reset=False):
    """Requests that failed in this thread: a list of (url, status)."""
    if reset or not hasattr(_local, "failed"):
        _local.failed, _local.resting = [], set()
    return _local.failed


def fetch(url, timeout=30, retries=1, agent=UA):
    """GET a page. Tries once more after a pause when the site is busy, down or silent.
    A site that says "too many requests" twice is left alone for the rest of the run."""
    page, host, failed = Page(""), _host(url), failures()
    if not url.lower().startswith(("http://", "https://")) or host in _local.resting:
        failed.append((url, 429 if host in _local.resting else 0))
        return page
    for attempt in range(retries + 1):
        try:
            out = subprocess.run(
                ["curl", "-sL", "--compressed", "--proto", "=http,https", "--proto-redir", "=http,https", "--max-redirs", "8",
                 "--max-filesize", str(MAX_BYTES), "-m", str(timeout), "-A", agent, "-w", _MARK + "%{http_code}", "--url", url],
                capture_output=True, timeout=timeout + 5)
            body, _, code = out.stdout.decode("utf-8", "ignore").rpartition(_MARK)
        except (OSError, subprocess.SubprocessError):  # network trouble must not kill a whole scan
            body, code = "", "0"
        page = Page(body)
        page.status = int(code) if code.isdigit() else 0
        time.sleep(SLOW.get(host, PAUSE))
        if page.ok or (400 <= page.status < 500 and page.status != 429):
            break  # a clear answer, good or bad: asking again will not change it
        if attempt < retries:
            time.sleep(12 if page.status == 429 else 3)
    if not page.ok:
        failed.append((url, page.status))
        if page.status == 429:
            _local.resting.add(host)
    return page


def allowed(url):
    """Does the site's robots.txt let scripts read this address? None when it cannot be told."""
    parts = urllib.parse.urlsplit(url)
    raw = fetch(f"{parts.scheme}://{parts.netloc}/robots.txt", retries=0)
    if not raw.ok or "<html" in raw[:500].lower():
        return True if getattr(raw, "status", 0) == 404 else None
    rules = urllib.robotparser.RobotFileParser()
    rules.parse(raw.splitlines())
    return rules.can_fetch("phd-hunter", url)
