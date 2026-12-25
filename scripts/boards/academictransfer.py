"""AcademicTransfer, the Netherlands."""
import re

from .base import parse_date, pick, posting, quote, text, walk

SITE = "https://www.academictransfer.com"
_DAY = r"\s+(\d{1,2}\s+\w{3}\s*[’']\d{2})"


def _read(card):
    m = re.search(r'href="(/en/jobs/\d+/[^"]+)"', card)
    title = pick(r"<h3[^>]*>(.*?)</h3>", card)
    if not (m and title):
        return None
    flat = text(card)
    published = pick("Published" + _DAY, flat)
    # After the dates come the city and the employer: "Eindhoven", "Eindhoven University of Technology (TU/e)"
    pieces = [text(x) for x in re.findall(r">([^<>]{2,})<", card.split("Published")[-1])] if "Published" in card else []
    pieces = [p for p in pieces if p and not re.match(r"^\d{1,2}\s+\w{3}", p) and len(p) < 120]
    return posting(
        "academictransfer", SITE + m.group(1), title, country="Netherlands",
        org=pieces[-1] if pieces else (flat.split(published)[-1].strip() if published else ""),
        city=pieces[0] if len(pieces) > 1 else "",
        deadline=parse_date(pick("Deadline" + _DAY, flat)), posted=parse_date(published),
        summary=pick(r"<p[^>]*>(.*?)</p>", card))


def search(query, pages, spec):
    return walk(pages, lambda page: f"{SITE}/en/jobs/?q={quote('phd ' + query)}&page={page}",
                lambda page: re.findall(r"<article\b.*?</article>", page, flags=re.S), _read, full=10)
