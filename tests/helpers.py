"""Shared by the tests. No test touches the network or your own data: `Sandbox`
points every path at a temporary folder, `online` answers requests from a dict."""
import contextlib
import datetime as dt
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import progress  # noqa: E402
import scan  # noqa: E402
import store  # noqa: E402
import web  # noqa: E402
from boards.base import posting  # noqa: E402

CFG = json.loads((ROOT / "templates" / "search.example.json").read_text(encoding="utf-8"))


def day(offset):
    return (store.today() + dt.timedelta(days=offset)).isoformat()


def make(title, summary="", country="Germany", deadline=None, source="test", **extra):
    """A scored posting."""
    p = posting(source, "https://example.org/" + title.replace(" ", "-"), title, org=extra.pop("org", "Uni"), country=country,
                deadline=day(30) if deadline is None else deadline, summary=summary)
    p.update(extra)
    return scan.prefilter(p, CFG)


class Sandbox(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(store.use, store.ROOT)
        self.root = Path(tmp.name)
        away = mock.patch.object(progress, "DOWNLOADS", self.root / "Downloads")
        away.start()
        self.addCleanup(away.stop)
        store.use(self.root)
        store.write_atomic(store.CONFIG, json.dumps(CFG))

    def put(self, *postings):
        store.save_postings({p["id"]: p for p in postings})

    def run_script(self, module, *argv):
        """Run a script's main() the way the command line does; returns what it printed."""
        out = io.StringIO()
        with mock.patch.object(sys, "argv", [module.__name__] + [str(a) for a in argv]), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            try:
                module.main()
            except SystemExit as stop:
                if isinstance(stop.code, str):
                    out.write(stop.code)
        return out.getvalue()


def online(answers, status=200):
    """Replace the network: the longest key found in the address decides the answer, anything else is a 404."""
    def fetch(url, **kw):
        key = max((k for k in answers if k in url), key=len, default=None)
        page = web.Page(answers[key] if key else "")
        page.status = status if key else 404
        if not page.ok:
            web.failures().append((url, page.status))
        return page
    return mock.patch.object(web, "fetch", fetch)
