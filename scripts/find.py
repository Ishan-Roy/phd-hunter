#!/usr/bin/env python3
"""Look for open PhD positions on a topic. No setup, no account, no AI.

    python3 scripts/find.py "computational neuroscience"
    python3 scripts/find.py "machine translation" "speech recognition"   # several topics
    python3 scripts/find.py "marine ecology" --country Norway --country Sweden

Sweeps the same boards as scan.py with settings made from your words, lists the
best matches and writes a page to browse them. Everything goes to data/try/, so
a search you have set up already is not touched. This is a keyword match: whether
you are eligible, and whether a position fits you, takes /phd-hunter setup and evaluate.
"""
import argparse
import json
import re
import sys
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dashboard  # noqa: E402
import places  # noqa: E402
import scan  # noqa: E402
import store  # noqa: E402
from boards import euraxess  # noqa: E402

EXAMPLE = Path(__file__).resolve().parent.parent / "templates" / "search.example.json"
MAX_FIELDS = 3  # EURAXESS research fields to walk: each one costs up to a minute
# Words that say little about a topic on their own.
COMMON = set("""a an and the of for in on to with from by at as or its new using based approach approaches method methods system systems study studies
science sciences research theory applied advanced modern analysis engineering technology technologies development design data learning model models
modelling modeling machine computational digital social human general phd doctoral position positions""".split())


def words(topic):
    """The words of a topic that mean something alone: "marine ecology" gives both, "machine learning" gives none."""
    return [w for w in re.findall(r"[^\W\d_]+", topic.lower()) if len(w) > 3 and places.fold(w) not in COMMON]


def stems(text):
    """Words without a plural s, so that "neuroscience" meets the field "Neurosciences"."""
    return {w.rstrip("s") for w in re.findall(r"[a-z]+", places.fold(text)) if w not in COMMON}


def facets(topics):
    """The EURAXESS research fields that share a word with a topic, or every field when none does."""
    listed = json.loads(euraxess.IDS.read_text(encoding="utf-8"))["research_fields"]
    ranked = []
    for name, value in listed.items():
        best = max(2 * (places.fold(name) == places.fold(t)) + len(stems(name) & stems(" ".join(words(t)))) for t in topics)
        if best:
            ranked.append((-best, len(name), name, value))
    return {name: value for _, _, name, value in sorted(ranked)[:MAX_FIELDS]} or {"Any field": euraxess.PHD}


def settings(topics, countries=(), languages=("English",)):
    """Search settings made from the topics alone; everything else as in the example file."""
    cfg = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    single = list(dict.fromkeys(w for t in topics if len(t.split()) > 1 for w in words(t)))
    cfg.update(queries=list(topics), candidate_languages=list(languages), msca_blocked_countries=[], min_score_to_keep=9,
               extra_countries=[c for c in countries if places.outside(places.country(c), [])], country_bonus={},
               weights={"strong": {"points": 28, "terms": list(topics)}, "medium": {"points": 9, "terms": single}})
    cfg["sources"]["euraxess"].update(facets=facets(topics), pages=3)
    return cfg


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("topic", nargs="+", help="a research topic in English, in quotes; several are fine")
    ap.add_argument("--country", action="append", default=[], help="only this country (repeatable)")
    ap.add_argument("--speaks", action="append", default=[], help="a working language besides English (repeatable)")
    ap.add_argument("--top", type=int, default=10, help="how many to print")
    ap.add_argument("--no-open", action="store_true", help="do not open the page in the browser")
    args = ap.parse_args()
    topics = [t for t in (" ".join(t.split()) for t in args.topic) if t]
    if not topics:
        ap.error("name a research topic, for example \"marine ecology\"")

    store.use(store.ROOT / "data" / "try")
    cfg = settings(topics, args.country, ["English", *args.speaks])
    store.write_atomic(store.CONFIG, json.dumps(cfg, indent=1, ensure_ascii=False))
    print(f"Looking for PhD positions on {', '.join(topics)}. The boards are read politely, one page at a time, so this takes about a minute.\n", file=sys.stderr)
    results = scan.collect(scan.choose(argparse.Namespace(source=None), cfg["sources"]), topics, cfg)

    postings = {}  # every search starts afresh
    scan.absorb(postings, [p for r in results.values() for p in r.posts], cfg)
    wanted = {places.country(c) for c in args.country}
    postings = {k: p for k, p in postings.items() if not wanted or places.country(p.get("country")) in wanted}
    store.save_postings(postings)
    notes = scan.health(results, [])
    for note in notes:
        print(f"  ! {note}", file=sys.stderr)
    found = sorted((p for p in postings.values() if p["prefilter"] >= cfg["min_score_to_keep"]), key=lambda p: (-p["prefilter"], p.get("deadline") or "9999"))

    read = sum(r.listed for r in results.values())
    print(f"\n{len(found)} open position{'' if len(found) == 1 else 's'} match, out of {read} listed on {sum(1 for r in results.values() if r.listed)} boards.\n")
    for p in found[:args.top]:
        print(f"  {p['title'][:90]}\n    {', '.join(filter(None, (p['org'][:60], p['country'])))} · deadline {p['deadline'] or 'not listed'}\n    {p['url']}\n")
    if not found:
        print("Try a broader or a second topic: python3 scripts/find.py \"your topic\" \"a wider one\"\n")
        return
    page = dashboard.write(trial=True)
    print(f"All of them, to browse and sort: {page}")
    print("Next: /phd-hunter setup in your AI assistant, to check which of these you are eligible for and which fit you.")
    if not args.no_open:
        webbrowser.open(page.as_uri())


if __name__ == "__main__":
    main()
