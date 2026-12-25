"""The one place that knows where data lives and how it is written.

Every script reads and writes postings, the tracker and the contacts through
this module. Two promises:

  * A write is all or nothing. Files are written next to the target and moved
    into place, so a crash or a full disk never leaves half a tracker.
  * Nobody overwrites anybody. A script that spends minutes on the network
    opens the store only at the end, with `edit_postings()`, which reads the
    current file under a lock, lets the caller change it, and saves it.

Not a command: import it.
"""
import contextlib
import csv
import datetime as dt
import io
import json
import os
import re
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

T_FIELDS = ["tid", "added", "institution", "country", "position", "url", "deadline", "status",
            "fit", "supervisor", "report", "next_action", "next_date", "notes"]
C_FIELDS = ["name", "role", "institution", "email", "tid", "channel", "status", "date", "notes"]
L_FIELDS = ["tid", "referee", "email", "status", "asked", "due", "notes"]  # reference letters
H_FIELDS = ["date", "tid", "from", "to"]  # every status change, written by edit_tracker()
STATUSES = ["discovered", "evaluated", "shortlisted", "contacted", "drafting", "applied",
            "interview", "offer", "accepted", "rejected", "withdrawn", "expired", "skipped", "unverified"]
OPEN = ["discovered", "evaluated", "shortlisted", "contacted", "drafting"]  # still to be submitted
SENT = ["applied", "interview", "offer", "accepted", "rejected"]
ADVANCED = ["interview", "offer", "accepted"]

LOCK_WAIT = 30    # seconds to wait for another script to finish writing
LOCK_STALE = 120  # a lock this old belongs to a script that died


def use(root):
    """Point every path at another folder. Tests use it to stay away from real data."""
    global ROOT, DATA, POSTINGS, TRACKER, CONTACTS, LETTERS, HISTORY, SCAN_LOG, CONFIG, REPORTS, OUTPUT, PROFILE, ADS
    ROOT = Path(root)
    DATA = ROOT / "data"
    POSTINGS, TRACKER, CONTACTS = DATA / "postings.json", DATA / "tracker.csv", DATA / "contacts.csv"
    LETTERS, HISTORY = DATA / "letters.csv", DATA / "history.csv"
    SCAN_LOG, ADS = DATA / "scan_log.json", DATA / "ads"
    CONFIG, REPORTS, OUTPUT, PROFILE = ROOT / "config" / "search.json", ROOT / "reports", ROOT / "output", ROOT / "profile"


use(ROOT)


# ---------- dates ----------

def today():
    return dt.date.today()


def days_left(iso):
    """Days from today to an ISO date, or None when it is empty or not a date."""
    try:
        return (dt.date.fromisoformat(iso) - today()).days
    except (ValueError, TypeError):
        return None


# ---------- files ----------

def write_atomic(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(content)
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise


_threads, _depth = threading.RLock(), 0


@contextlib.contextmanager
def lock():
    """One writer at a time, across processes and threads. Nested use is fine."""
    global _depth
    with _threads:
        _depth += 1
        try:
            if _depth > 1:
                yield
            else:
                with _file_lock():
                    yield
        finally:
            _depth -= 1


@contextlib.contextmanager
def _file_lock():
    DATA.mkdir(parents=True, exist_ok=True)
    path, waited = DATA / ".lock", 0.0
    while True:
        try:
            fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode())
            os.close(fd)
            break
        except FileExistsError:
            with contextlib.suppress(OSError):
                if time.time() - path.stat().st_mtime > LOCK_STALE:
                    path.unlink()
                    continue
            if waited >= LOCK_WAIT:
                sys.exit(f"Another phd-hunter script is still writing. Try again in a moment, or delete {path} if nothing is running.")
            time.sleep(0.1)
            waited += 0.1
    try:
        yield
    finally:
        with contextlib.suppress(OSError):
            path.unlink()


def read_json(path, default):
    path = Path(path)
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        sys.exit(f"{path} is not valid JSON ({exc}). Nothing was changed. Fix it or restore a backup before running again.")


def load_postings():
    return read_json(POSTINGS, {})


def save_postings(postings):
    write_atomic(POSTINGS, json.dumps(postings, indent=1, ensure_ascii=False))


@contextlib.contextmanager
def edit_postings():
    """Change the store safely: `with edit_postings() as postings: ...`. Saved unless the block raises."""
    with lock():
        postings = load_postings()
        yield postings
        save_postings(postings)


def read_csv(path):
    path = Path(path)
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8-sig") as fh:
        return [{k: (v or "") for k, v in row.items() if k} for row in csv.DictReader(fh)]


def write_csv(path, fields, rows):
    path = Path(path)
    extra = []  # columns the user added by hand are kept
    for r in rows:
        extra += [k for k in r if k not in fields and k not in extra]
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=list(fields) + extra)
    w.writeheader()
    for r in rows:
        w.writerow({f: r.get(f, "") for f in list(fields) + extra})
    write_atomic(path, buf.getvalue())


@contextlib.contextmanager
def edit_csv(path, fields):
    with lock():
        rows = read_csv(path)
        yield rows
        write_csv(path, fields, rows)


@contextlib.contextmanager
def edit_tracker(on=""):
    """Change the tracker. Every status change is also written to data/history.csv,
    dated `on` (default: today), so answer times can be worked out later."""
    with lock():
        rows = read_csv(TRACKER)
        before = {r["tid"]: r.get("status", "") for r in rows}
        yield rows
        write_csv(TRACKER, T_FIELDS, rows)
        moves = [{"date": on or today().isoformat(), "tid": r["tid"], "from": before.get(r["tid"], ""), "to": r.get("status", "")}
                 for r in rows if r.get("status", "") != before.get(r["tid"], "")]
        if moves:
            write_csv(HISTORY, H_FIELDS, read_csv(HISTORY) + moves)


def person(c):
    """What makes two contact rows the same person: the address, or name plus institution. Per application."""
    who = c.get("email", "").strip().lower() or f"{c.get('name', '').strip().lower()}|{c.get('institution', '').strip().lower()}"
    return who, c.get("tid", "").strip().lower()


def contacts():
    """Contacts with one row per person and application: older files hold one row per update."""
    latest = {}
    for c in read_csv(CONTACTS):
        key = person(c)
        latest[key] = {k: v or latest.get(key, {}).get(k, "") for k, v in c.items()}
    return list(latest.values())


def load_config():
    """Read config/search.json, or stop with a plain instruction when it is not set up yet."""
    if not CONFIG.exists():
        sys.exit("config/search.json is missing. Run /phd-hunter setup, or copy "
                 "templates/search.example.json to config/search.json and edit it.")
    return read_json(CONFIG, {})


# ---------- shared lookups ----------

def find(postings, pid):
    if pid in postings:
        return postings[pid]
    matches = [p for k, p in postings.items() if k.endswith(pid) or pid in k]
    if len(matches) == 1:
        return matches[0]
    sys.exit(f"No unique posting for '{pid}' ({len(matches)} matches).")


def next_tid(rows):
    nums = [int(r["tid"][1:]) for r in rows if re.fullmatch(r"A\d+", r.get("tid", ""))]
    return f"A{max(nums, default=0) + 1:03d}"


def track(pid, status="shortlisted", on=""):
    """Copy a posting into the tracker, dated `on` (default: today). Returns (tid, message); tid is None when it was already there."""
    with edit_postings() as postings, edit_tracker(on) as rows:
        p = find(postings, pid)
        known = next((r for r in rows if r.get("url") and r["url"] in [p["url"]] + p.get("also_on", [])), None)
        if known:
            return None, f"Already in the tracker as {known['tid']}."
        tid = next_tid(rows)
        rows.append({"tid": tid, "added": on or today().isoformat(), "institution": p.get("org", ""), "country": p.get("country", ""),
                     "position": p["title"], "url": p["url"], "deadline": p.get("deadline", ""), "status": status,
                     "fit": p.get("fit", ""), "report": p.get("report", "")})
        p["status"], p["tid"] = "tracked", tid
        return tid, f"Tracked as {tid}."


def dismiss(pid, reason):
    with edit_postings() as postings:
        p = find(postings, pid)
        p["status"], p["dismiss_reason"] = "dismissed", reason
        return p["id"]


def gated(p):
    """A flag says something in the advert probably rules the candidate out."""
    return any(f.startswith("gate-") or f.endswith("-blocks") for f in p.get("flags", []))
