"""EURAXESS, all of Europe. Keyword search does not work for scripts, but the
filters do. Each research field is walked twice: first every offer its employer
marked as a PhD position, then the newest other first-stage-researcher offers
in Europe, because many employers leave that mark out."""
import json
import re
from pathlib import Path

import places
from .base import Found, country, parse_date, pick, posting, text, walk

SITE = "https://euraxess.ec.europa.eu"
IDS = Path(__file__).resolve().parent.parent.parent / "reference" / "euraxess-fields.json"
PHD, FIRST_STAGE = "positions%3Aphp_positions", "job_research_profile%3A447"  # "php" is how the site spells it
MARKED_PAGES = 15


def _read(card):
    m = re.search(r'href="(/jobs/\d+)"[^>]*>(.*?)</a>', card, flags=re.S)
    if not m:
        return None
    labels = [text(x) for x in re.findall(r'<span\s+class="ecl-label[^"]*"[^>]*>(.*?)</span>', card, flags=re.S)]
    return posting(
        "euraxess", SITE + m.group(1), text(m.group(2)),
        org=pick(r'primary-meta-item">\s*(?:<a[^>]*>)?(.*?)(?:</a>)?\s*</li>', card),
        country=country(next((lb for lb in labels if lb and lb.upper() != "JOB"), "")),
        deadline=parse_date(pick(r'id-Application-Deadline.*?<time datetime="([^"]+)"', card)),
        posted=parse_date(pick(r"Posted on:\s*([^<]+)", card)),
        summary=pick(r'ecl-content-block__description">(.*?)</div>', card),
        field=pick(r'id-Research-Field.*?ecl-u-flex-column">(.*?)<div class="id-', card),
        funding=pick(r'id-Funding-Programme.*?ecl-u-flex-column">(.*?)</div>', card))


def _walk(filters, pages, since):
    query = "&".join(f"f%5B{i}%5D={f}" for i, f in enumerate(filters))
    return walk(pages, lambda page: f"{SITE}/jobs/search?{query}&page={page}",
                lambda page: page.split('id="job-teaser-content"')[1:], _read, full=10, first=0, since=since)


def search(query, pages, spec):
    listed = json.loads(IDS.read_text(encoding="utf-8"))["countries"]
    region = [f"job_country%3A{i}" for name, i in listed.items() if not places.outside(name, spec.get("extra_countries"))]
    out, seen, since = Found(), set(), spec.get("since", "")
    out.truncated = True  # the second walk never covers everything
    for field in (spec.get("facets") or {"Computer science": "job_research_field%3A78"}).values():
        marked = _walk([PHD, field], max(pages, MARKED_PAGES), since)
        for p in marked:
            p["doctoral"] = "yes"
        for p in marked + _walk([FIRST_STAGE, field] + region, pages, since):
            out.listed += 1
            if p["id"] not in seen:
                seen.add(p["id"])
                out.append(p)
    return out
