#!/usr/bin/env python3
"""Read the full advert behind promising postings and extract what decides an application.

    python3 scripts/enrich.py                # every open posting worth reading that was not read yet
    python3 scripts/enrich.py --min 25 --limit 40
    python3 scripts/enrich.py --id euraxess-f62e72f3 --force

"Worth reading" means a prefilter score of at least --min, or a title that says
nothing about the topic ("PhD position", "Universitätsassistent*in Praedoc"):
only the advert can tell what those are about.

For each advert it saves the text to data/ads/<id>.txt and records signals:

    lang-required:<Language>   a language other than English is demanded (counts as a gate)
    lang-plus:<Language>       that language is an advantage only
    needs-proposal             research proposal, project outline or research statement requested
    needs-english-test         IELTS / TOEFL / Cambridge asked for
    gmat-gre                   GMAT or GRE mentioned
    wants-publications         publication record expected
    maybe-self-funded          self-funded or tuition wording found: check the funding
    msca                       Marie Skłodowska-Curie funding (mobility rule applies)
    suspicious-text            wording aimed at an AI reader; read the advert yourself before trusting it

plus the deadline when the board gave none, start date, number of places, credits,
salary line, duration, contact emails and the sentence stating the degree
requirement. Text the page hides from visitors is left out. Scores are then
recomputed with the advert text included. Signals are regex heuristics over
untrusted page text: they point at what to verify in /evaluate, they are not verdicts.
"""
import argparse
import concurrent.futures
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import advert  # noqa: E402
import matching  # noqa: E402
import pages  # noqa: E402
import scan  # noqa: E402
import store  # noqa: E402
from advert import analyse  # noqa: E402,F401
from boards import advert_html  # noqa: E402


def says_nothing(p):
    """A title made of standard words only, with no summary to go by."""
    own = [w for w in matching.normal_title(p["title"]).split() if w not in matching.GENERIC and not w.isdigit()]
    return len(own) < 2 and len(p.get("summary", "")) < 120


def read_already(p):
    """Was the advert read? One that came with a feed still needs its page when it gave no deadline."""
    return "enriched" in p and not (p["enriched"] == "feed" and not p.get("deadline"))


def choose(postings, floor, limit, force):
    todo = [p for p in postings.values()
            if p.get("status") in ("new", "seen", "evaluated", "tracked")
            and not {"expired", "outside-region", "not-phd-role"} & set(p.get("flags", []))
            and (p.get("prefilter", 0) >= floor or (says_nothing(p) and not p.get("ad_digest")))
            and (force or not read_already(p))]
    todo.sort(key=lambda p: (p.get("prefilter", 0) < floor, -p.get("prefilter", 0)))
    return todo[:limit]


def read_advert(url):
    """The advert as a pages.Page, or None when a script cannot read it."""
    page = pages.read(advert_html(url), url)
    return None if pages.blocked(page.text) else page


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--min", type=int, help='lowest prefilter score to read (default: "min_score_to_keep" in the config)')
    ap.add_argument("--limit", type=int, default=120)
    ap.add_argument("--id", action="append")
    ap.add_argument("--force", action="store_true", help="re-read adverts that were already read")
    a = ap.parse_args()

    cfg = store.load_config()
    floor = a.min if a.min is not None else cfg.get("min_score_to_keep", 15)
    postings = store.load_postings()
    todo = [store.find(postings, i) for i in a.id] if a.id else choose(postings, floor, a.limit, a.force)
    if not todo:
        sys.exit("Nothing to read. Lower --min, or use --force.")

    # Each site is read one page at a time; different sites run side by side. The store is opened only afterwards.
    by_site = {}
    for p in todo:
        by_site.setdefault(p["url"].split("/")[2], []).append(p)
    texts = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(12, len(by_site))) as pool:
        for got in pool.map(lambda group: [(p["id"], read_advert(p["url"])) for p in group], by_site.values()):
            texts.update(got)

    before, unreadable = {}, []
    with store.edit_postings() as postings:
        for pid, got in texts.items():
            p = postings.get(pid)
            if not p:
                continue
            before[pid] = p.get("prefilter", 0)
            if got is None:
                p["enriched"] = "unreadable"
                unreadable.append(p)
                continue
            store.write_atomic(store.ADS / f"{pid}.txt", f"URL: {p['url']}\n---\n{got.text}")
            advert.record(p, got.text, got.hidden, got.data)
        scan.rescore(postings, cfg)

    print(f"Read {len(texts) - len(unreadable)} adverts ({len(unreadable)} could not be read by script: open those in the browser pane).\n")
    shown = sorted((postings[i] for i in before if postings[i]["enriched"] != "unreadable"), key=lambda p: -p["prefilter"])
    low = [p for p in shown if p["prefilter"] < floor and not a.id]
    for p in shown:
        if p in low:
            continue
        delta = p["prefilter"] - before[p["id"]]
        print(f"{p['prefilter']:3d} {f'{delta:+d}' if delta else '':>4s}  {p['id']}  {p['title'][:66]}")
        bits = list(p.get("signals", []))
        for key, label in (("salary", "pay"), ("start", "start"), ("places", "places")):
            if p.get(key):
                bits.append(f"{label}: {str(p[key])[:70]}")
        when = p.get("deadline") or "no deadline"
        when += " (read from the advert" + (", day and month could be swapped)" if p.get("deadline_unclear") else ")") if p.get("deadline_from") == "advert" else ""
        when = f"CLOSED, the advert says: {p['closed']}" if p.get("closed") else p.get("deadline_note") or when
        print(f"          {p.get('org', '')[:36]} | {p['country']} | {when} | {'; '.join(bits) or 'no signals'}")
    if low:
        print(f"\n{len(low)} read and below {floor}: not about your themes, or not a doctoral post.")
    for p in unreadable:
        print(f"unreadable: {p['id']}  {p['url']}")


if __name__ == "__main__":
    main()
