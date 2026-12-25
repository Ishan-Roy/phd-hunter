#!/usr/bin/env python3
"""Are the positions you care about still open?

    python3 scripts/alive.py              # tracked applications in progress + scored postings (fit >= 3.5)
    python3 scripts/alive.py --min-fit 3.0

Re-fetches each advert and reports: open, closed (page gone or says so),
deadline passed, or unreadable (the site needs a browser). It also says when
the advert now gives another deadline than the one on record.
Run it before spending an evening on an application. Read-only; it changes
nothing except marking postings whose page is clearly gone as expired.
"""
import argparse
import concurrent.futures
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pages  # noqa: E402
import store  # noqa: E402
from boards import advert_html  # noqa: E402
from dates import find_deadline  # noqa: E402

CLOSED = (r"no longer (?:available|accepting|open)|position (?:has been|is) filled|vacancy (?:is|has been|has) (?:closed|expired|filled)|"
          r"this (?:job|vacancy|position|advert\w*) (?:has expired|is closed|has closed|is no longer)|applications? (?:are|is) (?:now )?closed|"
          r"deadline has passed|job not found|page not found|404 not found|ad has expired|offer (?:has )?expired|"
          r"stelle ist (?:nicht mehr|bereits)|nicht mehr verfügbar|vacature is (?:gesloten|verlopen)|annonsen (?:är|er) (?:inte|ikke) längre|sista ansökningsdag har passerat")


def judge(raw, known_deadline):
    """(verdict, detail) for the HTML of an advert page."""
    if getattr(raw, "status", 200) in (404, 410):
        return "CLOSED", f"the page is gone (HTTP {raw.status})"
    page = pages.read(raw)
    gone = re.search(CLOSED, page.text[:6000], flags=re.I)
    if gone:
        return "CLOSED", gone.group(0)
    if pages.blocked(page.text):
        return "unreadable", "open it in a browser"
    found = page.data.get("deadline") or find_deadline(page.text)[0]
    today = store.today().isoformat()
    if known_deadline and found and found > known_deadline and found >= today:
        return "open", f"the advert now says {found} (on record: {known_deadline}). Update the deadline"
    if known_deadline and found and today <= found < known_deadline:
        return "open", f"CAREFUL: the advert says {found}, earlier than the {known_deadline} on record. Check it"
    deadline = known_deadline or found
    if deadline and deadline < today:
        return "DEADLINE PASSED", deadline
    return "open", f"{store.days_left(deadline)} days left" if deadline else "no deadline found"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--min-fit", type=float, default=3.5)
    a = ap.parse_args()

    items = {}
    for r in store.read_csv(store.TRACKER):
        if r["status"] in store.OPEN and r.get("url"):
            items[r["url"]] = (r["tid"], f"{r['institution']}: {r['position']}", r.get("deadline", ""), None)
    for pid, p in store.load_postings().items():
        if (p.get("fit") or 0) >= a.min_fit and p.get("status") in ("evaluated", "tracked") and p["url"] not in items:
            items[p["url"]] = (pid, f"{p.get('org', '')}: {p['title']}", p.get("deadline", ""), pid)
    if not items:
        sys.exit("Nothing to check yet: track or score some positions first.")

    by_site = {}
    for url in items:
        by_site.setdefault(url.split("/")[2] if url.count("/") >= 2 else "", []).append(url)
    verdicts = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, len(by_site))) as pool:
        for got in pool.map(lambda urls: [(u, judge(advert_html(u), items[u][2])) for u in urls], by_site.values()):
            verdicts.update(got)
    for url, (label, name, _, _) in items.items():
        verdict, detail = verdicts[url]
        print(f"{verdict:16s} {label:28s} {name[:60]}\n{'':16s} {detail}")
    closed = [items[u][3] for u, v in verdicts.items() if v[0] == "CLOSED" and items[u][3]]
    if closed:
        with store.edit_postings() as postings:
            for pid in closed:
                if pid in postings:
                    postings[pid]["status"] = "expired"


if __name__ == "__main__":
    main()
