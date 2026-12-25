"""Aalto University, Finland."""
import re

from .base import doctoral, parse_date, pick, posting, walk


def _read(item):
    m = re.search(r'href="(/en/open-positions/[^"]+)"', item)
    title = pick(r'href="/en/open-positions/[^"]+">(.*?)</a>', item)
    if not (m and title):
        return None
    return posting("aalto", "https://www.aalto.fi" + m.group(1), title, org="Aalto University", country="Finland", city="Espoo",
                   deadline=parse_date(pick(r'Closes on:\s*<time datetime="([^"]+)"', item)))


def search(query, pages, spec):
    return doctoral(walk(max(pages, 6), lambda page: f"https://www.aalto.fi/en/open-positions?page={page}",
                         lambda page: page.split('class="aalto-listing__item-title"')[1:], _read, full=10, first=0))
