"""KTH Royal Institute of Technology, Stockholm. One table with every vacancy."""
import html
import re

from .base import Found, doctoral, fetch, parse_date, pick, posting, text


def _read(row):
    m = re.search(r'<a href="(/lediga-jobb/\d+[^"]*)">', row)
    if not m:
        return None
    cells = [text(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, flags=re.S)]
    return posting("kth", "https://www.kth.se" + html.unescape(m.group(1)), pick(r'<a href="/lediga-jobb/[^"]*">(.*?)</a>', row),
                   org="KTH Royal Institute of Technology", country="Sweden", city=cells[1] if len(cells) > 1 else "",
                   field=cells[2] if len(cells) > 2 else "", deadline=parse_date(cells[-1]) if cells else "")


def search(query, pages, spec):
    rows = re.findall(r"<tr>\s*<td class=\"job-title\".*?</tr>", fetch("https://www.kth.se/lediga-jobb?l=en"), flags=re.S)
    return doctoral(Found(filter(None, map(_read, rows))))
