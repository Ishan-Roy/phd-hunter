#!/usr/bin/env python3
"""Watch the pages where positions appear before, or instead of, a job board:
a chair's vacancies page, a group's "join us" page, a graduate school.

    python3 scripts/watch.py add URL --name "Chair of X, Uni Y" --country Germany
    python3 scripts/watch.py                 # read every page, report what is new
    python3 scripts/watch.py list
    python3 scripts/watch.py remove URL

A line counts when it speaks of a doctoral post and of an opening. The first
check reports what is open now; later checks report only lines that were not
there before. New openings go into data/postings.json like any scanned
position (source "watch"), so they are scored, listed and evaluated the same
way. Read-only, one request per page. The list is kept in data/watch.json.
"""
import argparse
import json
import re
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import advert  # noqa: E402
import matching  # noqa: E402
import pages  # noqa: E402
import places  # noqa: E402
import scan  # noqa: E402
import store  # noqa: E402
import web  # noqa: E402
from boards.base import posting  # noqa: E402
from dates import find_deadline  # noqa: E402

OPENING = re.compile(
    r"\bopen(?:ing|ings)?\b|vacan|position|\bapply|applications?\b|hiring|looking for|recruit|join (?:us|our)|\bwanted\b|funded|studentship|"
    r"stelle|ausschreib|bewerb|gesucht|zu besetzen|ledig|s[oø]ker|stilling|tj[aä]nst|anst[aä]llning|vacature|gezocht|"
    r"\bposte\b|recrut|\boffre|bando|posizion|convocatoria|\bplaza|avoin|haetta", re.I)
PAST = re.compile(r"\b(?:former|alumni|defen[cs]e|defended|graduated|completed|closed|filled|expired|no (?:open|vacan|current)|currently no|not (?:hiring|recruiting)|"
                  r"abgeschlossen|besetzt|ehemalig|keine (?:offenen|freien)|geen (?:open )?vacatures)\w*", re.I)

SENTENCE = re.compile(r"[.…!?]$|^(?:we|the|this|in this|as an?|are you|our|you|wir|sie|die|der|das|f[uü]r|vi|du|wij|je|nous|le|la)\b", re.I)


def openings(page, url):
    """[(line, link, teaser)] on a page that speak of an open doctoral post."""
    links = {re.sub(r"\s+", " ", label).strip(): href for href, label in page.links if href.split("#")[0] != url}
    lines = [re.sub(r"\s+", " ", line).strip(" -•*|>") for line in page.text.splitlines()]
    lines = [line for line in lines if len(line) >= 8]
    found, last = {}, -9
    for i, line in enumerate(lines):
        if len(line) > 400 or not matching.is_doctoral(line) or PAST.search(line):
            continue
        link = next((href for label, href in links.items() if len(label) > 7 and (line in label or (label in line and len(label) * 2 >= len(line)))), "")
        if not (OPENING.search(line) or (link and OPENING.search(urllib.parse.unquote(link)))):
            continue
        if not link and (i - last <= 2 and len(line) > 110 or i - last <= 6 and len(line) > 60 and SENTENCE.search(line)):
            continue  # the text under a headline that was just counted
        below = []  # what the page says under this headline, up to the next one
        for t in lines[i + 1:i + 6]:
            if matching.is_doctoral(t) and OPENING.search(t) and (t in links or len(t) < 110) and not SENTENCE.search(t):
                break
            below.append(t)
        if advert.closed("\n".join(below)):
            last = i
            continue
        # No page of its own: a link that scrolls to the line in the browser.
        teaser = next((t for t in lines[i + 1:i + 3] if len(t) > 110), "")
        found.setdefault(line, (link or f"{url}#:~:text={urllib.parse.quote(line[:60], safe='')}", teaser))
        last = i
    return [(line, link, teaser) for line, (link, teaser) in found.items()]


def read_all(watched):
    """{url: page or None}. None: the page could not be read, which is not the same as no openings."""
    out = {}
    for url in watched:
        raw = web.fetch(url)
        page = pages.read(raw, url)
        out[url] = page if raw.ok and not pages.blocked(page.text, shortest=80) else None
    return out


def cmd_check(a):
    path = store.DATA / "watch.json"
    watched = store.read_json(path, {})
    if not watched:
        sys.exit('No pages on the watch list yet. Add one: python3 scripts/watch.py add URL --name "Chair of X, Uni Y"')
    cfg, read = store.load_config(), read_all(watched)
    fresh, silent = [], []
    with store.lock():
        watched = store.read_json(path, {})  # it may have changed while the pages were loading
        for url, page in read.items():
            entry = watched.get(url)
            if entry is None:
                continue
            if page is None:
                silent.append(entry["name"])
                continue
            now = openings(page, url)
            for line, link, teaser in now:
                if line not in entry.get("lines", []):
                    p = posting("watch", link, line[:200], org=entry["name"], country=entry.get("country", ""),
                                deadline=find_deadline(f"{line}. {teaser}")[0], summary=teaser or line)
                    p["query"] = url
                    fresh.append(p)
            entry["lines"], entry["checked"] = [line for line, _, _ in now], store.today().isoformat()
        with store.edit_postings() as postings:
            new, _, _ = scan.absorb(postings, fresh, cfg)
        store.write_atomic(path, json.dumps(watched, indent=1, ensure_ascii=False))
    print(f"{len(read) - len(silent)} page(s) read, {len(new)} new opening(s).\n")
    for pid in new:
        scan.show(postings[pid])
    for name in silent:
        print(f"Could not read: {name}. Open it in a browser.")


def cmd_add(a):
    url = a.url.strip()
    if not url.lower().startswith(("http://", "https://")):
        sys.exit("Give the full address of the page, starting with https://")
    if web.allowed(url) is False:
        sys.exit("That site asks scripts not to read this page (robots.txt). Open it in a browser now and then instead.")
    with store.lock():
        path = store.DATA / "watch.json"
        watched = store.read_json(path, {})
        name = a.name or urllib.parse.urlsplit(url).netloc
        watched[url] = {**watched.get(url, {"lines": [], "added": store.today().isoformat()}), "name": name,
                        "country": places.country(a.country) or places.guess(name)}
        store.write_atomic(path, json.dumps(watched, indent=1, ensure_ascii=False))
    print(f"Watching {name} ({len(watched)} page(s) in all). Check now: python3 scripts/watch.py")


def cmd_remove(a):
    with store.lock():
        path = store.DATA / "watch.json"
        watched = store.read_json(path, {})
        hits = [u for u, e in watched.items() if a.url in (u, e["name"])]
        if len(hits) != 1:
            sys.exit("Not on the list. See: python3 scripts/watch.py list")
        del watched[hits[0]]
        store.write_atomic(path, json.dumps(watched, indent=1, ensure_ascii=False))
    print("Removed.")


def cmd_list(a):
    for url, e in store.read_json(store.DATA / "watch.json", {}).items():
        print(f"{e['name'][:44]:44s} checked {e.get('checked', 'never'):10s} {len(e.get('lines', []))} opening(s)\n     {url}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("check"); s.set_defaults(fn=cmd_check)
    s = sub.add_parser("add"); s.add_argument("url"); s.add_argument("--name", default=""); s.add_argument("--country", default=""); s.set_defaults(fn=cmd_add)
    s = sub.add_parser("remove"); s.add_argument("url", help="the address or the name"); s.set_defaults(fn=cmd_remove)
    s = sub.add_parser("list"); s.set_defaults(fn=cmd_list)
    a = ap.parse_args()
    getattr(a, "fn", cmd_check)(a)


if __name__ == "__main__":
    main()
