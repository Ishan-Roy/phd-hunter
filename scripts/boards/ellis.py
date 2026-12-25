"""ELLIS, the European network for machine learning. Its board mixes doctoral,
postdoc and faculty posts from member groups."""
import re

from .base import doctoral, guess, parse_date, pick, posting, walk

SITE = "https://ellis.eu"


def _read(card):
    m = re.search(r'href="(/research/jobs/\d{4}-[^"]+)"', card)
    title = pick(r'href="/research/jobs/\d{4}-[^"]+"[^>]*>(.*?)</a>', card)
    if not (m and title):
        return None
    line = pick(r"(Apply by.*?)</span>", card).split("•")  # "Apply by 31/12/26 • Milan • ELLIS Site"
    place = line[1].strip() if len(line) > 1 else ""
    org = re.search(r"\bat (?:the )?([A-Z].*)$", title)
    return posting("ellis", SITE + m.group(1), title, org=org.group(1) if org else "ELLIS network", city=place,
                   country=guess(place) or guess(title), deadline=parse_date(line[0]), field="machine learning")


def search(query, pages, spec):
    return doctoral(walk(max(pages, 6), lambda page: f"{SITE}/research/jobs?page={page}",
                         lambda page: page.split('wire:key="')[1:], _read, full=10))
