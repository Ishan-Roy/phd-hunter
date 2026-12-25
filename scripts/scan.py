#!/usr/bin/env python3
"""phd-hunter scanner: sweep European academic job boards for PhD positions and prefilter them.

    python3 scripts/scan.py                 # all boards, all queries
    python3 scripts/scan.py --source euraxess --source lund
    python3 scripts/scan.py --source jobsacuk --query "agentic AI"
    python3 scripts/scan.py --rescore       # reapply config/search.json, no network
    python3 scripts/scan.py --boards        # list every board and whether it is on

Standard library only. Pages are fetched with curl, read-only; the parsers are
in scripts/boards/. Results are merged into data/postings.json; nothing is ever
applied to or sent. The prefilter score (0-100) is a keyword heuristic that
decides what is worth a proper evaluation. It is not the fit score: /evaluate
and /rank produce that.
"""
import argparse
import collections
import concurrent.futures
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import advert  # noqa: E402
import matching  # noqa: E402
import places  # noqa: E402
import store  # noqa: E402
import web  # noqa: E402
from boards import BOARDS, enabled, universities  # noqa: E402

Result = collections.namedtuple("Result", "posts listed failed errors complete")
# Boards that are read in a browser and imported (scripts/import_postings.py): doctoral posts only.
IMPORTED = {"academicpositions"}
PER_TIER = 4  # keywords that count per tier: a long advert is not a better one


# ---------- scoring ----------

def prefilter(p, cfg):
    """Keyword score 0-100, flags, and the reasons. Cheap triage only."""
    title = places.fold(p["title"])
    blob = places.fold(" ".join([p["title"], p.get("summary", ""), p.get("field", "")]))
    digest = places.fold(p.get("ad_digest", ""))  # advert text, read by scripts/enrich.py
    flags = []

    doctoral = matching.is_doctoral(p["title"])
    excluded = matching.POSTDOC.search(p["title"]) or any(re.search(rx, p["title"], flags=re.I) for rx in cfg.get("role_exclude", []))
    board = BOARDS.get(p["source"])
    known = doctoral or p.get("doctoral") == "yes" or p["source"] in IMPORTED or bool(board and board.doctoral)
    if (excluded and not doctoral) or p.get("doctoral") == "no":
        flags.append("not-phd-role")
    elif not known and not any(re.search(rx, p["title"], flags=re.I) for rx in cfg.get("role_include", [])):
        flags.append("role-unclear")
    if places.outside(p.get("country"), cfg.get("extra_countries")):
        flags.append("outside-region")

    score, hits, why = 0, [], []
    for tier, spec in cfg["weights"].items():
        found = []
        for term in spec["terms"]:
            name, points = term.strip(), 1.5 if spec["points"] > 0 else 1
            for text, where, weight in ((title, "title", points), (blob, "", 1), (digest, "advert", 0.5)):  # only in the body: half
                form = text and matching.find(term, text)
                if form:
                    foreign = f"as {form.replace('*', '')}" if form != name else ""
                    found.append((weight, name, ", ".join(filter(None, (where, foreign)))))
                    break
        found = sorted(found, key=lambda f: -f[0])[:PER_TIER]
        score += sum(f[0] for f in found) * spec["points"]
        hits += [f[1] for f in found]
        if found:
            why.append(f"{tier}: " + ", ".join(t + (f" ({where})" if where else "") for _, t, where in found))
    bonus = {places.country(c): v for c, v in cfg.get("country_bonus", {}).items()}.get(places.country(p.get("country")), 0)
    if bonus:
        score += bonus
        why.append(f"{p['country']} {bonus:+d}")

    signals = p.get("signals", [])
    if "msca" in signals or re.search(r"msca|marie (?:sk|curie)", places.fold(p.get("funding", "")) + " " + blob):
        flags.append("msca")
        if places.country(p.get("country")) in {places.country(c) for c in cfg.get("msca_blocked_countries", [])}:
            flags.append("msca-mobility-rule-blocks")
            score -= 40

    days = store.days_left(p.get("deadline"))
    if days is None and not p.get("closed"):
        flags.append("check-deadline" if p.get("deadline_note") else "no-deadline-listed")
    elif p.get("closed") or days < 0:
        flags.append("expired")
    elif days <= cfg.get("urgent_days", 10):
        flags.append(f"urgent-{days}d")
    if p.get("left_board"):
        flags.append("left-board")
    if p.get("repost_of"):
        flags.append("repost")
    if any(m["to"] > m["from"] for m in p.get("deadline_moves", [])):
        flags.append("deadline-extended")

    # Signals read from the full advert by scripts/enrich.py
    spoken = {lang.lower() for lang in cfg.get("candidate_languages", ["English"])}
    if spoken & {"swedish", "norwegian", "danish"}:
        spoken.add("scandinavian")
    for sig in signals:
        if sig.startswith("lang-required:"):
            lang = sig.split(":")[1].lower()
            if lang not in spoken:  # otherwise the candidate works in it: not a gate
                flags.append("gate-language-" + lang)
                score -= 15  # a pattern saw this, not a person: lower it, never hide it
        elif sig == "maybe-self-funded":
            flags.append("check-funding")
            score -= 10

    if "not-phd-role" in flags or "outside-region" in flags:
        score = min(score, 5)
    p["prefilter"], p["flags"] = max(0, min(100, round(score))), flags
    p["hits"], p["why"] = hits[:12], "; ".join(why)
    return p


def rescore(postings, cfg):
    for p in postings.values():
        prefilter(p, cfg)
        gone = "expired" in p["flags"] or (p.get("left_board") and not p.get("deadline"))
        if gone and p.get("status") in ("new", "seen"):
            p["status"] = "expired"


# ---------- merging ----------

def absorb(postings, found, cfg):
    """Merge fresh results into the store. Returns (new ids, [(id, changes)], left out per country)."""
    today, index = store.today().isoformat(), matching.Index(postings)
    new, changed, outside = [], [], collections.Counter()
    for p in found:
        text = p.pop("advert", "")
        old, how = index.find(p)
        if how == "same":
            changes = matching.merge(old, p, today)
            index.add(old)
            if changes:
                old["news"] = "; ".join(changes)  # shown once by `ops.py new`
                changed.append((old["id"], changes))
            continue
        if text:
            advert.record(p, text, when="feed")
        prefilter(p, cfg)
        if "outside-region" in p["flags"]:
            outside[p["country"]] += 1
            continue
        if "not-phd-role" in p["flags"] or "expired" in p["flags"]:
            continue  # never worth keeping: postdocs, chairs, closed calls
        if how == "repost":
            p["repost_of"] = old["id"]
        if text:
            store.write_atomic(store.ADS / f"{p['id']}.txt", f"URL: {p['url']}\n---\n{text}")
        p.update(first_seen=today, last_seen=today, status="new")
        postings[p["id"]] = p
        index.add(p)
        new.append(p["id"])
    return new, changed, outside


def mark_gone(postings, results):
    """A posting that a complete, healthy list no longer shows was filled, closed or withdrawn."""
    today, gone = store.today().isoformat(), []
    for name, r in results.items():
        if not r.complete:
            continue
        online = {p["id"] for p in r.posts}
        for p in postings.values():
            if p["source"] == name and p["id"] not in online and not p.get("left_board"):
                p["left_board"] = today
                p["news"] = "no longer on its board"
                gone.append(p["id"])
    return gone


def prune(postings, keep_days=30):
    """Drop what will never be looked at again, so the store stays small and fast:
    untouched postings that are not doctoral roles, lie outside the region, or closed
    a month ago. Anything scored, tracked or dismissed is kept as history."""
    cutoff = (store.today() - dt.timedelta(days=keep_days)).isoformat()
    stale = [pid for pid, p in postings.items()
             if p.get("status") in ("new", "seen", "expired") and not p.get("fit")
             and (("not-phd-role" in p.get("flags", []) and p.get("doctoral") != "no")  # read and turned down: kept, or it returns as new
                  or "outside-region" in p.get("flags", [])
                  or (p.get("deadline") or p.get("left_board") or "9999") < cutoff)]
    for pid in stale:
        del postings[pid]
    return len(stale)


# ---------- fetching ----------

def run_board(name, spec, queries):
    """Everything one board returns. Never raises: a broken parser must not stop the other boards."""
    board, posts, seen, errors = BOARDS[name], [], set(), []
    web.failures(reset=True)
    listed, truncated = 0, False
    for q in ["__all__"] if board.feed else queries:
        try:
            got = board.search(q, spec.get("pages", 1), spec)
        except Exception as exc:
            errors.append(f"{type(exc).__name__}: {exc}")
            continue
        listed, truncated = listed + max(getattr(got, "listed", 0), len(got)), truncated or getattr(got, "truncated", True)
        for p in got:
            if p["id"] not in seen:
                seen.add(p["id"])
                p["query"] = q
                posts.append(p)
    failed = [status for _, status in web.failures()]
    return Result(posts, listed, failed, errors, board.feed and listed > 0 and not (truncated or failed or errors))


def setup_of(spec):
    """A short mark of a board's settings, to notice when they changed since the last scan."""
    return hashlib.sha1(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:8]


def last_read(name, spec, log):
    """The day this board was last read without trouble and with the same settings, or ''."""
    for e in reversed(log):
        if e.get("counts", {}).get(name) and name not in e.get("failed", {}) and e.get("setup", {}).get(name) == setup_of(spec):
            return e["date"]
    return ""


def board_spec(name, cfg, log):
    """What a parser gets to know: its own settings, extra countries, and from when on to read."""
    spec = cfg.get("sources", {}).get(name, {})
    last = last_read(name, spec, log)
    since = (dt.date.fromisoformat(last) - dt.timedelta(days=2)).isoformat() if last else ""
    return {"extra_countries": cfg.get("extra_countries", []), "since": since, **spec}


def collect(names, queries, cfg, log=()):
    """Read every board, side by side. Requests to one site stay sequential and paced."""
    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(12, len(names) or 1)) as pool:
        jobs = {pool.submit(run_board, n, board_spec(n, cfg, log), queries): n for n in names}
        for job in concurrent.futures.as_completed(jobs):
            name, r = jobs[job], job.result()
            results[name] = r
            print(f"{name:18s} {len(r.posts):4d} positions" + (f" of {r.listed} listed" if r.listed > len(r.posts) else ""), file=sys.stderr)
    return results


def health(results, log):
    """What looks wrong, in words: a site that is down is not a parser that broke."""
    notes = []
    for name in sorted(results):
        r = results[name]
        last = next((e["counts"][name] for e in reversed(log) if e.get("counts", {}).get(name)), 0)
        when = next((e["date"] for e in reversed(log) if e.get("counts", {}).get(name)), "")
        codes = ", ".join(sorted({f"HTTP {c}" if c else "no answer" for c in r.failed}))
        if r.errors:
            notes.append(f"{name}: the parser stopped with an error ({r.errors[0][:120]}). See scripts/boards/.")
        elif r.failed and not r.listed:
            notes.append(f"{name}: the site did not answer ({codes}). Try again later.")
        elif r.failed:
            notes.append(f"{name}: {len(r.failed)} page(s) did not load ({codes}), so results are incomplete.")
        elif not r.listed:
            notes.append(f"{name}: nothing found" + (f", but {last} on {when}. The page layout probably changed: see scripts/boards/." if last else "."))
        elif last >= 20 and r.listed < last * 0.3 and r.complete:
            notes.append(f"{name}: only {r.listed} listed, {last} on {when}. The page layout may have changed.")
    return notes


# ---------- main ----------

def show(p):
    flags = " ".join(f"[{f}]" for f in p["flags"])
    print(f"{p['prefilter']:3d}  {p['id']}  {p['title'][:78]}")
    print(f"     {p['org'][:50]} | {p['country']} | deadline {p['deadline'] or '?'} {flags}")
    if p.get("why"):
        print(f"     why: {p['why'][:150]}")
    print(f"     {p['url']}")


def choose(args, sources):
    if not args.source:
        return [n for n in BOARDS if enabled(n, sources)]
    names = []
    for n in args.source:
        names += list(universities()) if n == "universities" else [n]
    unknown = [n for n in names if n not in BOARDS]
    if unknown:
        sys.exit(f"Unknown board: {', '.join(unknown)}. Available: universities (all of them), {', '.join(BOARDS)}")
    return list(dict.fromkeys(names))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", action="append", help="limit to a board (repeatable); 'universities' means all university portals")
    ap.add_argument("--query", action="append", help="override the config queries (repeatable)")
    ap.add_argument("--full", action="store_true", help="read EURAXESS from the start again instead of from the last scan on")
    ap.add_argument("--rescore", action="store_true", help="rescore stored postings, no network")
    ap.add_argument("--boards", action="store_true", help="list the boards and stop")
    ap.add_argument("--top", type=int, default=25, help="how many new postings to print")
    args = ap.parse_args()

    cfg = store.load_config()
    sources = cfg.get("sources", {})
    if args.boards:
        for n, b in BOARDS.items():
            print(f"{'on ' if enabled(n, sources) else 'off'}  {n:18s} {'feed' if b.feed else 'search'}  {b.home}")
        return

    # All network work happens first; the store is opened only to merge.
    log = store.read_json(store.SCAN_LOG, [])
    results = {} if args.rescore else collect(choose(args, sources), args.query or cfg.get("queries", []), cfg, [] if args.full else log)
    with store.edit_postings() as postings:
        new, changed, outside = absorb(postings, [p for r in results.values() for p in r.posts], cfg)
        gone = mark_gone(postings, results)
        rescore(postings, cfg)
        removed = prune(postings)
        if results and not args.query:
            notes = health(results, log)
            log.append({"date": store.today().isoformat(), "counts": {n: r.listed for n, r in results.items()},
                        "failed": {n: r.failed for n, r in results.items() if r.failed}, "notes": notes,
                        "setup": {n: setup_of(sources.get(n, {})) for n in results}})
            store.write_atomic(store.SCAN_LOG, json.dumps(log[-60:], indent=1))
        else:
            notes = health(results, [])

    for note in notes:
        print(f"  ! {note}", file=sys.stderr)
    floor = cfg.get("min_score_to_keep", 15)
    fresh = sorted((postings[i] for i in new if i in postings), key=lambda p: -p["prefilter"])
    keep = [p for p in fresh if p["prefilter"] >= floor and p["status"] == "new"]
    found = sum(len(r.posts) for r in results.values())
    print(f"\n{found} results, {len(new)} new, {len(keep)} above prefilter {floor}. "
          f"Store now holds {len(postings)} postings" + (f" ({removed} stale ones removed)" if removed else "") + ".")
    if outside:
        print(f"{sum(outside.values())} outside Europe left out ({', '.join(f'{c} {n}' for c, n in outside.most_common(6))}). "
              'To keep a country, add it to "extra_countries" in config/search.json.')
    for pid, changes in changed:
        if pid in postings:
            print(f"Changed: {pid} {postings[pid]['title'][:60]}: {'; '.join(changes)}")
    watched = [postings[i] for i in gone if i in postings and (postings[i].get("fit") or postings[i].get("tid"))]
    for p in watched:
        print(f"No longer on its board: {p['id']} {p['title'][:60]}. Check it with scripts/alive.py.")
    print()
    pool = keep if not args.rescore else sorted(
        (p for p in postings.values() if p["status"] in ("new", "seen") and p["prefilter"] >= floor), key=lambda p: -p["prefilter"])
    for p in pool[:args.top]:
        show(p)
    if len(pool) > args.top:
        print(f"\n... {len(pool) - args.top} more: python3 scripts/ops.py postings")


if __name__ == "__main__":
    main()
