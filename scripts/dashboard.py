#!/usr/bin/env python3
"""Write dashboard.html: an offline, single-file view of the pipeline.

    python3 scripts/dashboard.py

A shortlist to go through one position at a time, what is new and why it matched,
the deadlines ahead, every position worth a look, your applications, people,
letters, and how the boards are doing. Clicks exported from the shortlist (I
applied, Save) are brought into the tracker first, each one once. The page is templates/dashboard-page.html with your data put in; it loads nothing from
the internet and stays on your computer.
"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agenda  # noqa: E402
import progress  # noqa: E402
import store  # noqa: E402

TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "dashboard-page.html"
FIELDS = ("id", "title", "org", "country", "deadline", "deadline_unclear", "deadline_note", "url", "source", "prefilter", "fit", "status", "flags", "verdict",
          "summary", "signals", "salary", "start", "places", "report", "why", "news", "first_seen", "tid", "city", "duration", "degree_line",
          "contacts", "gates_failed", "enriched")
AHEAD = 60  # days on the timeline


def write(trial=False):
    """Put the stored data into the page and return its path. `trial` marks the page scripts/find.py makes."""
    postings, floor = store.load_postings(), store.read_json(store.CONFIG, {}).get("min_score_to_keep", 15)
    tracker, contacts, letters = store.read_csv(store.TRACKER), store.contacts(), store.read_csv(store.LETTERS)
    shown = [{k: p[k] for k in FIELDS if p.get(k)} for p in postings.values()
             if p.get("status") in ("new", "seen", "evaluated", "tracked") and (p.get("prefilter", 0) >= floor or p.get("fit"))]
    log = store.read_json(store.SCAN_LOG, [])
    data = {
        "today": store.today().isoformat(), "trial": trial, "stored": len(postings), "ahead": AHEAD, "postings": shown, "tracker": tracker,
        "contacts": contacts, "letters": letters, "synced": progress.synced()[-2000:],
        "scan": log[-1] if log else None, "kept": Counter(p.get("source", "") for p in postings.values()),
        "due": [dict(zip(("days", "kind", "who", "what", "url"), item)) for item in agenda.due_items(tracker, contacts, letters, postings, AHEAD)],
    }
    payload = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")  # nothing in an advert can close the script
    page = TEMPLATE.read_text(encoding="utf-8").replace("__DATE__", f"{store.today():%d %B %Y}").replace("__DATA__", payload)
    out = store.ROOT / "dashboard.html"
    store.write_atomic(out, page)
    print(f"Wrote {out.name}: {len(shown)} positions, {len(tracker)} tracked, {len(contacts)} contacts.")
    return out


def main():
    done, problems = progress.import_clicks()
    for line in done:
        print(f"From the page: {line}")
    for line in problems:
        print(f"  ! {line}")
    write()


if __name__ == "__main__":
    main()
