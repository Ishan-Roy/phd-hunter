"""academics.com: Germany, Austria, Switzerland. The list shows no deadline;
enrich.py reads it from the advert."""
import html
import re

from .base import guess, parse_date, posting, quote, text, walk

SITE = "https://www.academics.com"


def _read(card):
    m = re.search(r'href="(/jobs/[^"]+)"\s+title="([^"]+)"', card)
    if not m:
        return None
    logo = re.search(r'alt="([^"]+?) - Logo"', card)
    org, flat = html.unescape(logo.group(1)).strip() if logo else "", text(card)
    # "... <employer> <city> + 3 Full Time Temporary 2026-12-16": the date is when it was posted
    tail = flat.rsplit(org, 1)[-1] if org and org in flat else ""
    place = re.match(r"\s*(.{2,60}?)\s+(?:\+ \d+ )?(?:Full Time|Part Time|Vollzeit|Teilzeit)", tail)
    city = place.group(1).strip() if place else ""
    return posting(
        "academics", SITE + m.group(1), html.unescape(m.group(2)), org=org, city=city,
        country=guess(city) or guess(org) or "Germany", posted=parse_date(tail[-12:]), summary=flat[:400])


def search(query, pages, spec):
    return walk(pages, lambda page: f"{SITE}/jobs?q={quote('phd ' + query)}&page={page}",
                lambda page: re.findall(r'<li id="job-teaser-\d+-container">.*?</li>', page, flags=re.S), _read, full=10)
