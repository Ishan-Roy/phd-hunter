"""ETH Zürich. One page with every vacancy; deadlines are only in the adverts."""
import re

from .base import Found, doctoral, fetch, parse_date, pick, posting


def _read(item):
    m = re.search(r'href="(/job/view/[^"]+)"', item)
    title = pick(r'job-ad__item__title">(.*?)</h3>', item)
    if not (m and title):
        return None
    details, company = pick(r'job-ad__item__details">(.*?)</div>', item), pick(r'job-ad__item__company">(.*?)</div>', item)
    return posting("ethz", "https://jobs.ethz.ch" + m.group(1), title, org="ETH Zürich", country="Switzerland",
                   city=details.split(",")[1].strip() if "," in details else "", posted=parse_date(company),
                   field=company.split("|")[-1].strip(), summary=details)


def search(query, pages, spec):
    items = fetch("https://jobs.ethz.ch/site/index").split('class="job-ad__item__wrapper"')[1:]
    return doctoral(Found(filter(None, map(_read, items))))
