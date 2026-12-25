"""Bring the clicks made on the dashboard's shortlist into the tracker. Not a command: dashboard.py runs it.

The page cannot write files, so "I applied" and "Save" stay in the browser until
its Export button puts phd-progress.json in Downloads. Each export holds every
click that is not in the tracker yet, so of several exports from one browser only
the newest counts: a click taken back before exporting again is gone. Each click
is applied once, and none moves an application backwards. The files are only read.
"""
import datetime as dt
import json
import os
from pathlib import Path

import ops
import store

DOWNLOADS = Path.home() / "Downloads"
MAX_BYTES = 5_000_000


def synced_file():
    return store.DATA / "progress_synced.json"


def synced():
    """Ids of the clicks that are in the tracker already."""
    return store.read_json(synced_file(), [])


def exports():
    """The newest export of each browser, oldest first, and what could not be read."""
    newest, problems, files = {}, [], [store.DATA / "progress.json"]
    try:
        files += sorted(DOWNLOADS / n for n in os.listdir(DOWNLOADS) if n.startswith("phd-progress") and n.endswith(".json"))
    except FileNotFoundError:
        pass
    except OSError as exc:  # macOS asks before a program may look into Downloads
        problems.append(f"{DOWNLOADS} could not be opened ({exc.strerror}). Put phd-progress.json into data/ as progress.json instead.")
    for path in files:
        try:
            if not path.is_file():
                continue
            if path.stat().st_size > MAX_BYTES:
                raise ValueError("too large")
            found = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(found, dict) or not isinstance(found.get("changes"), list):
                raise ValueError("not an export of the dashboard")
        except (OSError, ValueError) as exc:
            problems.append(f"{path.name} was skipped: {exc}")
            continue
        browser, when = str(found.get("browser") or path), str(found.get("exported", ""))
        if browser not in newest or when >= newest[browser][0]:
            newest[browser] = (when, found["changes"])
    return [changes for _, changes in sorted(newest.values(), key=lambda e: e[0])], problems


def _day(text):
    """The day of the click, never in the future. Raises ValueError when it is no date."""
    return min(dt.date.fromisoformat(str(text)), store.today()).isoformat()


def apply(change):
    """One click. Returns what it did, or '' when the tracker was already further. Raises ValueError when it makes no sense."""
    pid, status = change.get("posting"), change.get("status")
    if change.get("kind") != "track" or status not in ("shortlisted", "applied"):
        raise ValueError("unknown kind of change")
    on, postings = _day(change.get("day")), store.load_postings()
    if pid not in postings:  # the exact id: a part of one must never pick another position
        raise ValueError(f"position {pid} is no longer stored")
    p = postings[pid]
    urls = {p["url"], *p.get("also_on", [])}
    row = next((r for r in store.read_csv(store.TRACKER) if r.get("url") in urls or (p.get("tid") and r["tid"] == p["tid"])), None)
    if row and (status == "shortlisted" or row["status"] in store.SENT + ["withdrawn"]):
        return ""
    tid = row["tid"] if row else store.track(pid, "shortlisted", on)[0]
    if status == "applied":
        ops.record_submission(tid, on)
    return f"{tid} {'applied' if status == 'applied' else 'saved'}: {p['title'][:60]}"


def import_clicks():
    """Apply every new click. Returns (what was done, what went wrong)."""
    found, problems = exports()
    if not any(found):
        return [], problems
    with store.lock():
        return _import(found, problems)


def _import(found, problems):
    done, known = [], list(synced())
    for changes in found:
        for change in changes:
            cid = change.get("id") if isinstance(change, dict) else None
            if not isinstance(cid, str) or not cid:
                problems.append("a change without an id was skipped")
                continue
            if cid in known:
                continue
            try:
                message = apply(change)
            except (ValueError, KeyError, OSError) as exc:  # one bad change must not stop the rest
                problems.append(f"{str(change.get('title') or cid)[:60]}: {exc}")
                continue
            known.append(cid)
            store.write_atomic(synced_file(), json.dumps(known))
            if message:
                done.append(message)
    return done, problems
