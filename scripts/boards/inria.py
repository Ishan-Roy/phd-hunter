"""Inria, the French institute for computer science. One page with every offer."""
import re

from .base import Found, doctoral, fetch, parse_date, pick, posting

SITE = "https://jobs.inria.fr"


def _read(item):
    m = re.search(r'href="(/public/classic/en/offres/[\d-]+)"', item)
    title = pick(r'href="/public/classic/en/offres/[\d-]+"[^>]*>(.*?)</a>', item)
    if not (m and title):
        return None
    return posting("inria", SITE + m.group(1), title, org="Inria", country="France",
                   city=pick(r"<b>Town/city</b>\s*:\s*([^<]+)", item), field=pick(r"<b>Inria Team</b>\s*:\s*([^<]+)", item),
                   deadline=parse_date(pick(r'Deadline to apply.*?<time datetime="([^"]+)"', item)))


def search(query, pages, spec):
    items = fetch(f"{SITE}/public/classic/en/offres").split('id="offre-desc-')[1:]
    return doctoral(Found(filter(None, map(_read, items))))
