"""Varbi, the recruitment system of most Swedish universities. Each site has an
RSS feed with the full advert text, so nothing has to be fetched twice."""
import html
import re

from .base import Found, doctoral, fetch, parse_date, pick, posting, text
from dates import find_deadline


def home(uni):
    return f"https://{uni['site']}.varbi.com/en/"


def _advert(raw):
    """Feed text is escaped twice. Unescape before stripping tags, never after."""
    for _ in range(3):
        raw = html.unescape(raw)
    return text(raw)


def search(name, uni, query, pages, spec):
    def read(item):
        link, title = pick(r"<link>(.*?)</link>", item), _advert(pick(r"<title>(.*?)</title>", item))
        if not (link and title):
            return None
        m = re.search(r"<description>(.*?)</description>", item, flags=re.S)
        advert = _advert(m.group(1)) if m else ""
        return posting(name, link, title, org=uni["name"], country=uni["country"], city=uni.get("city", ""),
                       deadline=find_deadline(advert)[0], posted=parse_rss_date(pick(r"<pubDate>(.*?)</pubDate>", item)),
                       summary=advert[:400], advert=advert)
    items = re.findall(r"<item>.*?</item>", fetch(home(uni) + "what:rssfeed/"), flags=re.S)
    return doctoral(Found(filter(None, map(read, items))))


def parse_rss_date(raw):
    return parse_date(re.sub(r"\s\d\d:\d\d:\d\d.*$", "", raw))  # "Tue, 22 Dec 2026 00:00:00 +0100"
