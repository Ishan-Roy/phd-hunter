"""SuccessFactors career sites: the same results table at many universities,
with columns that each of them uses in its own way. `columns` in
reference/universities.json says which column holds what."""
import re

from .base import Found, doctoral, parse_date, pick, posting, quote, walk


def home(uni):
    return f"https://{uni['site']}/search/"


def search(name, uni, query, pages, spec):
    columns = uni.get("columns", {})

    def read(row):
        m = re.search(r'href="(/job/[^"]+)"[^>]*>(.*?)</a>', row, flags=re.S)
        if not m:
            return None
        cell = {what: pick(rf'<td class="{col}[^"]*"[^>]*>(.*?)</td>', row) for what, col in columns.items()}
        p = posting(name, f"https://{uni['site']}{m.group(1)}", pick(r'class="jobTitle-link"[^>]*>(.*?)</a>', row) or pick(r"<a[^>]*>(.*?)</a>", row),
                    org=uni["name"], country=uni["country"], city=re.sub(r",\s*(?:[A-Z]{2}|\d{4})\b.*$", "", cell.get("city", "")) or uni.get("city", ""),
                    deadline=parse_date(cell.get("deadline", "")), posted=parse_date(cell.get("posted", "")), field=cell.get("field", ""))
        p["category"] = cell.get("category", "")
        return p

    out, seen = Found(), set()
    for word in uni.get("queries", ["phd"]):
        got = walk(max(pages, 8), lambda page, q=word: f"{home(uni)}?q={quote(q)}&startrow={page * 25}" + (f"&locale={uni['locale']}" if uni.get("locale") else ""),
                   lambda page: re.findall(r'<tr class="data-row.*?</tr>', page, flags=re.S), read, full=25, first=0)
        out.truncated = out.truncated or got.truncated
        out += [p for p in got if p["id"] not in seen]
        seen.update(p["id"] for p in got)
    return doctoral(out)
