"""What needs doing, and by when. One list for the commands, the terminal view and the dashboard. Not a command: import it."""
import store
from store import OPEN, days_left

FOLLOW_UP_AFTER = 10  # days without a reply to an outreach message
STRONG_FIT = 3.8      # an untracked position this good is worth a reminder
DONE = {"rejected", "withdrawn", "expired", "skipped", "accepted"}


def due_items(tracker, contacts, letters, postings, horizon=30):
    """[(days left, kind, who, what, url)], soonest first."""
    items, rows = [], {r["tid"]: r for r in tracker}
    for r in tracker:
        who, url = f"{r['tid']} {r['institution']}", r.get("url", "")
        d, n = days_left(r.get("deadline")), days_left(r.get("next_date"))
        if r["status"] in OPEN and d is not None and -1 <= d <= horizon:
            items.append((d, "DEADLINE", who, f"{r['position']} ({r['status']})", url))
        if r.get("next_action") and n is not None and n <= horizon and r["status"] not in DONE:
            items.append((n, "ACTION", who, r["next_action"], url))
    for t in letters:
        d, row = days_left(t.get("due")), rows.get(t["tid"])
        if t["status"] not in ("sent", "declined") and d is not None and d <= horizon and (not row or row["status"] in OPEN):
            items.append((d, "LETTER", f"{t['tid']} {t['referee']}", t["status"] + (f" since {t['asked']}" if t.get("asked") else ""), ""))
    for c in contacts:
        gone = days_left(c.get("date"))
        if c.get("status") == "sent" and gone is not None and gone <= -FOLLOW_UP_AFTER:
            items.append((0, "FOLLOW-UP", c["name"], f"{c['institution']}: sent {-gone} days ago, no reply logged", ""))
    tracked = {r.get("url") for r in tracker}
    for p in postings.values():
        d = days_left(p.get("deadline"))
        if (p.get("fit") or 0) >= STRONG_FIT and p.get("status") == "evaluated" and p["url"] not in tracked and d is not None and 0 <= d <= horizon:
            items.append((d, "UNTRACKED", f"fit {p['fit']} {p.get('org', '')}", p["title"], p["url"]))
    return sorted(items)


def load(horizon=30):
    return due_items(store.read_csv(store.TRACKER), store.contacts(), store.read_csv(store.LETTERS), store.load_postings(), horizon)
