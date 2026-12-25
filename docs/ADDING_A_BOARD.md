# Adding a board

## First: is it a university on a shared system?

Many are, and then it takes one line in `reference/universities.json` and no code.

| System | How to recognise it | Entry |
|---|---|---|
| Varbi | the vacancies are at `<site>.varbi.com` (most Swedish universities) | `"lund": {"system": "varbi", "site": "lu", "name": "Lund University", "country": "Sweden", "city": "Lund"}` |
| SuccessFactors | the address has `/search/?q=`, and adverts look like `/job/City-Title/123456789/` | also `queries` (words to search for) and `columns` (which table cell class holds deadline, posted, city, field, category) |

Then `python3 scripts/scan.py --source <key> --top 10`, and compare a handful of
results with the site. If a column is wrong, view the source of the results
page: each `<td class="colDepartment ...">` names itself.

## Otherwise: one small file

### 1. Check that it may be read

Open the listing page with `curl`, and the site's `/robots.txt`. If you get a
bot check, a login wall or an empty shell that needs JavaScript, or the page is
disallowed, stop: phd-hunter does not work around those. (A site that loads in
a normal browser can get a browser collector instead; see
`scripts/browser/academicpositions.js` and `scripts/collector.py`.)

### 2. Write `scripts/boards/myboard.py`

```python
"""My Board, one line on what it covers."""
import re

from .base import parse_date, pick, posting, quote, walk

SITE = "https://jobs.example.org"


def _read(card):
    m = re.search(r'href="(/jobs/\d+)"', card)
    title = pick(r"<h3[^>]*>(.*?)</h3>", card)
    if not (m and title):
        return None
    return posting("myboard", SITE + m.group(1), title, org=pick(r'class="org">(.*?)<', card),
                   country="Belgium", deadline=parse_date(pick(r"Deadline:\s*([^<]+)", card)))


def search(query, pages, spec):
    return walk(pages, lambda page: f"{SITE}/jobs?q={quote(query)}&page={page}",
                lambda page: re.findall(r'<article class="job">.*?</article>', page, flags=re.S), _read, full=20)
```

From `base`: `fetch(url)` (paced, one retry, knows the HTTP status), `pick(pattern,
html)` (first group as plain text), `parse_date`, `guess(place)` (country from a
city or name), `posting(...)`, `doctoral(posts)` (keeps the doctoral ones of a
portal that lists every vacancy) and `walk(...)`, which goes through result
pages: `full` is how many results a complete page has.

`search` returns a `Found` list. `Found.truncated` must be true when there were
more pages than were read: only a complete list may mark missing adverts as gone.

### 3. Register it

In `scripts/boards/__init__.py`, add one line to `BOARDS`:

- `feed=True` when it lists everything and needs no query, `False` for a
  search page, which is called once per query in the config
- `doctoral=True` when every result is a doctoral post, whatever its title says

Then an entry under `sources` in `templates/search.example.json` with `enabled`,
`pages` and a one-line `note`, and a row in the Boards table in `README.md`.

If the advert pages need their own way of reading (Jobbnorge loads its text from
a public service), add a function to `ADVERTS` in the same file.

### 4. Test it

Add a made-up page to `PAGES` in `tests/test_boards.py`: the shape of the real
one with fictional text, never a copy of a real advert. Then:

```bash
python3 -m unittest discover tests
```

```bash
python3 scripts/scan.py --source myboard --top 10
```

Check on a handful of results that title, institution, country, deadline and
URL are right, and that the URL opens the advert. Last, `doctor.py --online`
checks that every board answers and that its robots.txt allows the page.

## Notes

- Regex over HTML is deliberate: no dependencies, and a parser that breaks
  fails loudly. The scan tells a site that is down from a page that changed.
- Keep requests few. Listing pages only; `enrich.py` reads individual adverts
  later, and only for postings that pass the prefilter.
- Country names are the English ones in `scripts/places.py`.
- Looked at and not added, because a script gets no readable list: Copenhagen,
  DTU, SDU, KU Leuven, Luxembourg, CNRS, TU Wien. Campus France refuses scripts.
