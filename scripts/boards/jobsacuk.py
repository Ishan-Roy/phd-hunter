"""jobs.ac.uk PhD studentships. Mostly the UK, but universities elsewhere
(Milan, Geneva, Aarhus) advertise there too, so the country is read from the place."""
import re

from .base import guess, parse_date, pick, posting, quote, walk

SITE = "https://www.jobs.ac.uk"


def _read(card):
    m = re.search(r'<a href="(/job/[^"?]+)[^"]*"[^>]*>', card)
    title = pick(r'<a href="/job/[^"]+"[^>]*>(.*?)</a>', card)
    if not (m and title):
        return None
    org, place = pick(r'j-search-result__employer">(.*?)</div>', card), pick(r"Location:\s*([^<]+)", card)
    return posting(
        "jobsacuk", SITE + m.group(1), title, org=org,
        country=guess(place) or guess(org) or "United Kingdom", city=place,
        deadline=parse_date(pick(r"Closes</span>\s*<span[^>]*>(.*?)</span>", card)),
        posted=parse_date(pick(r"Date Placed:\s*</strong>\s*([^<]+)", card)),
        summary=pick(r'j-search-result__info">(.*?)</div>', card),
        field=pick(r'j-search-result__department">(.*?)</div>', card))


def search(query, pages, spec):
    return walk(pages, lambda page: f"{SITE}/search/?keywords={quote(query)}&jobTypeFacet%5B%5D=phds&startIndex={page * 25 + 1}&pageSize=25",
                lambda page: page.split('class="j-search-result__result')[1:], _read, full=25, first=0)
