"""Read the dates European job boards write. Not a command: import it.

`parse_date` returns an ISO date or '' and never raises: a date that does not
exist (30 February) is no date. Slashed dates are read day first, as in Europe,
unless only month first is possible.
"""
import datetime as dt
import re
import unicodedata

_NAMES = {
    1: "jan january januar januari janvier janv enero gennaio janeiro tammikuuta",
    2: "feb february februar februari fevrier fevr febrero febbraio fevereiro helmikuuta",
    3: "mar march marz maerz maart mrt mars marzo marco maaliskuuta",
    4: "apr april avril avr abril aprile huhtikuuta",
    5: "may mai mei maj mayo maggio maio toukokuuta",
    6: "jun june juni juin junio giugno junho kesakuuta",
    7: "jul july juli juillet juil julio luglio julho heinakuuta",
    8: "aug august augustus augusti aout agosto elokuuta",
    9: "sep sept september septembre septiembre settembre setembro syyskuuta",
    10: "oct okt october oktober octobre octubre ottobre outubro lokakuuta",
    11: "nov november novembre noviembre novembro marraskuuta",
    12: "dec dez des december dezember desember decembre diciembre dicembre dezembro joulukuuta",
}
MONTHS = {name: number for number, names in _NAMES.items() for name in names.split()}
_WORD = r"[^\W\d_]{3,}"
_PATTERNS = [
    ("ymd", re.compile(r"(?<!\d)(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})(?!\d)")),
    ("dmy", re.compile(r"(?<![\d.])(\d{1,2})([./-])\s?(\d{1,2})\2\s?(\d{4}|\d{2})(?![\d.]\d|\d)")),
    ("day_month", re.compile(rf"(?<!\d)(\d{{1,2}})(?:st|nd|rd|th|er|\.|º)?(?:\s+|(?<=\.)|-)(?:of\s+|de\s+)?({_WORD})\.?,?[\s-]*(?:de\s+)?(?:([’'])?(\d{{4}}|\d{{2}})(?![\d:.]\d|\d|\s*(?:h|uhr|am|pm)\b))?", re.I)),
    ("month_day", re.compile(rf"\b({_WORD})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?(?![\d:])(?:,?\s+(\d{{4}})(?!\d))?", re.I)),
]


def _month(word):
    plain = unicodedata.normalize("NFKD", word.lower()).encode("ascii", "ignore").decode()
    return MONTHS.get(plain)


def _build(year, month, day):
    try:
        return dt.date(int(year), int(month), int(day)) if 2000 <= int(year) <= 2100 else None
    except ValueError:
        return None


def _no_year(month, day):
    """No year given: the next time that date comes round, allowing for one just gone."""
    today = dt.date.today()
    this = _build(today.year, month, day)
    if this and this >= today - dt.timedelta(days=60):
        return this
    return _build(today.year + 1, month, day)


def candidates(raw):
    """Every date in the text, in order: (position, date, other reading or None)."""
    found = []
    for kind, rx in _PATTERNS:
        for m in rx.finditer(raw or ""):
            other = None
            if kind == "ymd":
                date = _build(*m.groups())
            elif kind == "dmy":
                a, sep, b, year = int(m.group(1)), m.group(2), int(m.group(3)), int(m.group(4))
                year += 2000 if year < 100 else 0
                date = _build(year, b, a)
                if sep == "/":  # 12/31/2026 can only be month first; 01/04/2027 could be either
                    flipped = _build(year, a, b)
                    date, other = (date, flipped if flipped != date else None) if date else (flipped, None)
            elif kind == "day_month":
                month, year = _month(m.group(2)), m.group(4)
                if not month:
                    continue
                if year and len(year) == 2:  # '26 is a year; a bare 12 after a date is rarely one
                    near = abs(int(year) - dt.date.today().year % 100) <= 3
                    year = 2000 + int(year) if m.group(3) or near else None
                date = _build(year, month, m.group(1)) if year else _no_year(month, m.group(1))
            else:
                month = _month(m.group(1))
                if not month:
                    continue
                date = _build(m.group(3), month, m.group(2)) if m.group(3) else _no_year(month, m.group(2))
            if date:
                found.append((m.start(), date, other))
    return sorted(found, key=lambda f: f[0])


def parse_date(raw):
    """The first date in the text as ISO, or ''."""
    found = candidates(raw)
    return found[0][1].isoformat() if found else ""


_CUE = re.compile(r"(?:application (?:deadline|closing date)|closing date(?: for applications)?|deadline(?: for (?:applications?|applying|submission))?|"
                  r"last (?:application )?(?:day|date)(?: (?:to apply|for applications?))?|apply (?:by|before|until|no later than)|(?:applications?|submitted|received|open) (?:\w+ ){0,6}?(?:by|before|until|no later than)|"
                  r"closes(?: on)?|bewerbungsfrist|bewerbungsschluss|bewerb\w+ (?:\w+ ){0,6}?bis(?: zum)?|sista ansökningsdag|ansök senast|søknadsfrist|ansøgningsfrist|"
                  r"date limite|scadenza|solliciteer(?:termijn|\w* v[oó]{1,2}r)|uiterste sollicitatiedatum|haku päättyy)", re.I)


def find_deadline(text):
    """The application deadline stated in an advert: (iso, ambiguous) or ('', False).

    Only a date right after deadline wording counts. When a slashed date can be
    read two ways, the earlier one that is not past is taken, so nobody is late.
    """
    today = dt.date.today()
    best = []
    for cue in _CUE.finditer(text or ""):
        near = [c for c in candidates(text[cue.end():cue.end() + 90])]
        if not near:
            continue
        _, date, other = near[0]
        if other:
            readings = sorted(d for d in (date, other) if d >= today)
            date, other = (readings[0], len(readings) > 1) if readings else (date, None)
        best.append((date, bool(other)))
    if not best:
        return "", False
    upcoming = [b for b in best if b[0] >= today]
    date, ambiguous = upcoming[0] if upcoming else best[0]
    return date.isoformat(), ambiguous
