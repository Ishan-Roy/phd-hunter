"""Technical University of Munich. The portal has a filter for doctoral posts."""
import re

from .base import parse_date, pick, posting, walk

SITE = "https://jobs.tum.de/stellen"


def _read(row):
    m = re.search(r'<a href="(https://jobs\.tum\.de/stellen/\d+[^"?]*)', row)
    title = pick(r'job-row__title">(.*?)</h3>', row)
    if not (m and title):
        return None
    meta = pick(r'job-row__meta">(.*?)</div>', row)
    return posting("tum", m.group(1), title, org="Technical University of Munich", country="Germany",
                   city=pick(r"·\s*([^·<]+?)\s*</p>", row.split("job-row__meta", 1)[-1]) or "Munich",
                   field=pick(r'job-row__title">.*?</h3>\s*<p[^>]*>(.*?)</p>', row),
                   deadline=parse_date(pick(r"(?:Apply by|Bewerbung bis|bis)\s+([\d.]+)", meta)), summary=meta)


def search(query, pages, spec):
    return walk(max(pages, 6), lambda page: f"{SITE}?category=doctoral&lang=en&page={page}",
                lambda page: page.split('<article class="job-row"')[1:], _read, full=10)
