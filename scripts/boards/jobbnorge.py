"""Jobbnorge, Norway. The public API has no free-text search, so the feed is
read once and doctoral posts are kept."""
import html
import json
import re

import web
from .base import Found, fetch, parse_date, posting
from matching import POSTDOC, is_doctoral


def search(query, pages, spec):
    out, seen = Found(), set()
    for page in range(1, pages + 1):
        try:
            jobs = json.loads(fetch(f"https://publicapi.jobbnorge.no/v3/Jobs?page={page}") or "{}").get("jobs", [])
        except (json.JSONDecodeError, AttributeError):
            jobs = []
        fresh = [j for j in jobs if j.get("id") not in seen]
        if not fresh:
            return out
        for j in fresh:
            seen.add(j["id"])
            out.listed += 1
            title, kind = j.get("title") or "", (j.get("jobType") or {}).get("name") or ""
            if not is_doctoral(title, kind) or (POSTDOC.search(title) and not is_doctoral(title)):
                continue
            place = (j.get("locations") or [{}])[0]
            out.append(posting(
                "jobbnorge", j.get("link") or "", title, org=j.get("employer") or "", country="Norway",
                city=place.get("area") or "", deadline=parse_date(j.get("deadline") or ""),
                posted=parse_date(j.get("publicationDate") or ""), summary=j.get("summary") or "", field=j.get("department") or ""))
    out.truncated = True
    return out


def advert(url):
    """The advert as HTML. The page itself is an empty shell that loads its text from this public service,
    one language at a time: 1 is Norwegian, 2 English, 3 Nynorsk. Most adverts exist in only one of them."""
    number, raw = re.search(r"/(?:stilling|job)/(\d+)", url), web.Page("")
    for language in (1, 2, 3) if number else ():
        raw = web.fetch(f"https://id.jobbnorge.no/api/JobListing?jobId={number.group(1)}&languageId={language}", timeout=35)
        try:
            parts = json.loads(raw or "{}").get("components") or []
        except (json.JSONDecodeError, AttributeError):
            parts = []
        if parts:
            return "".join(f"<h2>{html.escape(str(p.get('heading') or ''))}</h2><div>{p.get('text') or ''}</div>" for p in parts if isinstance(p, dict))
        if raw.status not in (200, 404):
            break  # down or busy: asking for another language will not help
    return raw
