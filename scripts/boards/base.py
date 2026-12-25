"""What every board parser uses. See docs/ADDING_A_BOARD.md."""
import hashlib
import html
import re
import urllib.parse

import web
from dates import parse_date  # noqa: F401  (re-exported for the parsers)
from matching import POSTDOC, is_doctoral
from places import country, guess  # noqa: F401

quote = urllib.parse.quote_plus


class Found(list):
    """Postings from one board. `truncated` means the page limit stopped the
    walk early, so a posting that is not in the list may still be online.
    `listed` counts what the pages showed before the doctoral filter: 0 means the
    parser found nothing, which is not the same as a quiet week without PhDs."""
    truncated = False
    listed = 0


def fetch(url, **kw):
    return web.fetch(url, **kw)


def text(fragment):
    """HTML to one line of plain text."""
    fragment = re.sub(r"<(script|style|svg)\b.*?</\1>", " ", fragment or "", flags=re.S)
    fragment = re.sub(r"<[^>]+>", " ", fragment)
    return re.sub(r"\s+", " ", html.unescape(fragment)).strip()


def pick(pattern, source):
    """First group of the first match as plain text, or ''."""
    m = re.search(pattern, source or "", flags=re.S)
    return text(m.group(1)) if m else ""


def make_id(source, url):
    return f"{source}-{hashlib.sha1(url.encode()).hexdigest()[:8]}"


def posting(source, url, title, org="", country="", city="", deadline="", posted="",
            summary="", field="", funding="", advert=""):
    p = {
        "id": make_id(source, url), "source": source, "url": url,
        "title": title.strip(), "org": org.strip(), "country": country.strip(),
        "city": city.strip(), "deadline": deadline, "posted": posted,
        "summary": summary.strip()[:600], "field": field.strip(), "funding": funding.strip(),
    }
    if advert:  # some feeds carry the whole advert: no need to fetch it again
        p["advert"] = advert
    return p


def doctoral(posts):
    """Portals list every vacancy. Keep the doctoral ones, read from title, field and category."""
    kept = Found(p for p in posts if is_doctoral(p["title"], p["field"], p.get("category"))
                 and not (POSTDOC.search(p["title"]) and not is_doctoral(p["title"])))
    kept.truncated, kept.listed = getattr(posts, "truncated", False), len(posts)
    for p in kept:
        p.pop("category", None)
    return kept


def walk(pages, page_url, cards_of, read, full, first=1, since=""):
    """Walk result pages: `cards_of(html)` splits a page, `read(card)` returns a posting or None.
    Stops at a short page, at `pages`, or when a page brings nothing new. For a list that is
    ordered newest first, `since` also stops it at the first page posted before that date."""
    out, seen = Found(), set()
    for page in range(first, first + pages):
        cards = cards_of(fetch(page_url(page)))
        fresh = [p for p in map(read, cards) if p and p["id"] not in seen]
        seen.update(p["id"] for p in fresh)
        out.extend(fresh)
        out.listed = len(out)
        if len(cards) < full or not fresh:
            return out
        if since and max((p["posted"] for p in fresh), default="9999") < since:
            break
    out.truncated = True
    return out
