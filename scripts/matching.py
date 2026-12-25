"""Which words count, which roles are doctoral, and which adverts are the same one.
Not a command: import it.
"""
import datetime as dt
import functools
import json
import re
from pathlib import Path

from places import country, fold

# ---------- roles ----------

# Doctoral posts in the languages European boards use. "Postdoctoral" is not one.
DOCTORAL = re.compile(
    r"\bph\.?\s?d\b|\bphds\b|phd[- ]|(?<!post)(?<!post[- ])(?<!post - )doctora(?:l|les?|te|ts?|nd\w*|nt\w*|at\w*|do)\b|doctoraats?\w*|doctoranda|doctorand|"
    r"doktorand|doktorgrad|doktorarbeit|doktorat|doktorsgrad|promotionss?telle|promotionsprojekt|promotionsvorhaben|promovier|promovend|"
    r"\bdissertation|(?<!post)pr(?:ae|ä|e)[- ]?doc|stipendiat|studentship|early[- ]stage research|\bESR ?\d|\bDC ?\d|"
    r"\bth[eè]se\b|dottorat|dottorand|\bdoutora(?:ndo|mento)|doktorant|doktoranck|v[aä]it[oö]skirja|tohtorikoulut|"
    r"PhD-stip|ph\.d\.-stip|cotutelle", re.I)
POSTDOC = re.compile(r"post[\s-]*doc|postdoktor|post-?doctora|doctor-assistent|forskare\b|assegn\w+ di ricerca", re.I)


def is_doctoral(*texts):
    return any(DOCTORAL.search(t or "") for t in texts)


# ---------- keywords ----------

# `chemistry` should find biochemistry, but `marine` should not find submarine.
_PREFIX = (r"(?:(?:agro|anthropo|archaeo|astro|bio|chemo|cross|cyber|electro|ethno|geo|glyco|hetero|histo|hydro|immuno|inter|"
           r"lipo|macro|mechano|meta|micro|morpho|multi|nano|neuro|opto|patho|petro|pharmaco|phospho|photo|physico|phyto|"
           r"psycho|quasi|radio|semi|socio|spectro|techno|tele|thermo|trans|ultra)[-\s]?){0,2}")


# Stems that begin everyday words of another language. In Swedish, "genom" is "through" and
# "genomföra" is "to carry out"; "kvantitativ" is quantitative, not quantum.
FALSE_FRIENDS = {"genom": r"(?=(?:e|es|i[ck]\w*|isk\w*|isch\w*|iq\w*)\b)", "kvant": r"(?!it|if)"}


@functools.lru_cache(maxsize=8192)
def term_rx(term, compounds=False):
    """A keyword as a pattern. It matches from the start of a word, so stems work
    ("biolog" finds biology and biologist). A term of up to three letters, or one with
    a space at its end, must be a whole word. Hyphen, space and accents do not matter;
    * stands for any ending. With `compounds`, a longer term may also end a word, because
    Swedish or German write "partikelfysik" where English writes "particle physics"."""
    core = fold(term.strip())
    body = r"[\s\-/]*".join(re.escape(w).replace(r"\*", r"\w*") for w in re.split(r"[\s\-]+", core) if w)
    if not body:
        return re.compile(r"(?!)")
    body += FALSE_FRIENDS.get(core, "")
    anywhere = compounds and len(core) >= 5 and not term[:1].isspace()
    head = "" if anywhere else r"(?<![a-z0-9])" + ("" if term[:1].isspace() or len(core) <= 3 else _PREFIX)
    whole = term[-1:].isspace() or (len(core) <= 3 and core.isalnum())
    return re.compile(head + body + (r"s?(?![a-z0-9])" if whole else ""))


@functools.lru_cache(maxsize=1)
def glossary():
    """English research terms -> their forms in other languages (reference/terms.json)."""
    path = Path(__file__).resolve().parent.parent / "reference" / "terms.json"
    listed = json.loads(path.read_text(encoding="utf-8"))
    return {fold(k): v for k, v in listed.items() if not k.startswith("_")}


@functools.lru_cache(maxsize=4096)
def other_languages(term):
    """The forms of an English keyword in other languages. A stem ("linguistic") finds its entry too."""
    key = re.sub(r"[\s\-]+", " ", fold(term)).strip()
    known = {re.sub(r"[\s\-]+", " ", k): v for k, v in glossary().items()}
    entry = known.get(key) or known.get(key.rstrip("s"))
    if not entry and len(key) >= 5 and " " not in key:
        entry = next((v for k, v in known.items() if k.startswith(key)), None)
    return tuple(entry or ())


def find(term, folded_text):
    """The form of the term that occurs, or ''. The text must already be folded with places.fold."""
    if term_rx(term).search(folded_text):
        return term.strip()
    return next((form.strip() for form in other_languages(term) if term_rx(form, True).search(folded_text)), "")


# ---------- the same advert twice ----------

_GENDER = re.compile(r"\((?:[mwfdxhi*]|gn|div|all genders?)(?:\s*[/|,._*]\s*(?:[mwfdxhi*]|gn|div))*\)|\b[mf]/[fmw](?:/[dx])?\b|\(?\d[.,]\d+\s*fte\)?|\(?\d{2,3}\s?%\)?", re.I)
GENERIC = set("""phd ph d doctoral doctorate doctorand doktorand doctor candidate candidates student students studentship position positions
researcher researchers research fellow fellowship assistant associate early stage in the a an of at for and to on with one two three four fully
funded open call vacancy job universitatsassistent universitatsassistentin praedoc prae doc predoc wissenschaftliche wissenschaftlicher r n m
mitarbeiter mitarbeiterin mitarbeitende stelle promotion promotionsstelle full time part year years department faculty university school institute
institut fakultat project projekt program programme scholarship stipendiat stipendium i im der die das fur und""".split())
_ORG_STOP = set("""university universiteit universitat universitet universita universite universidad universidade the of and for de la der di
department dept institute institut school technology technical science sciences college academic positions via ministry education research
faculty centre center national royal""".split())


def normal_title(title):
    return re.sub(r"[^a-z0-9]+", " ", fold(_GENDER.sub(" ", title or ""))).strip()


def _org_words(org):
    return {w for w in re.findall(r"[a-z]{3,}", fold(org)) if w not in _ORG_STOP}


def _days_apart(a, b):
    try:
        return abs((dt.date.fromisoformat(a) - dt.date.fromisoformat(b)).days)
    except (ValueError, TypeError):
        return 0  # one of them is not known: no conflict


def relation(p, q):
    """How two postings relate: "same" advert, a "repost" on the same board, or None.

    When in doubt they stay apart: seeing an advert twice costs a minute,
    not seeing one can cost the position.
    """
    title = normal_title(p["title"])
    if p["url"] == q["url"]:
        return "same"
    if not title or title != normal_title(q["title"]):
        return None
    own = [w for w in title.split() if w not in GENERIC]
    if not own:  # "PhD position", "Universitätsassistent*in Praedoc": says nothing
        return None
    where, there = country(p.get("country", "")), country(q.get("country", ""))
    if where and there and where != there:
        return None
    orgs, others = _org_words(p.get("org", "")), _org_words(q.get("org", ""))
    if p["source"] == q["source"]:  # a board lists an advert once: a second id is a new call
        return "repost" if len(title) >= 25 and (orgs & others or orgs == others) else None
    if _days_apart(p.get("deadline"), q.get("deadline")) > 2:
        return None
    if len(title) < 40 and not orgs & others:
        return None
    return "same"


class Index:
    """The stored postings, looked up by id, link and title."""

    def __init__(self, postings):
        self.postings, self.urls, self.titles = postings, {}, {}
        for p in postings.values():
            self.add(p)

    def add(self, p):
        for url in [p["url"]] + p.get("also_on", []):
            self.urls.setdefault(url, p["id"])
        self.titles.setdefault(normal_title(p["title"]), []).append(p["id"])

    def find(self, p):
        """(stored posting, "same" or "repost") or (None, None)."""
        pid = p["id"] if p["id"] in self.postings else self.urls.get(p["url"])
        if pid in self.postings:
            return self.postings[pid], "same"
        repost = None
        for pid in self.titles.get(normal_title(p["title"]), []):
            q = self.postings.get(pid)
            kind = relation(p, q) if q else None
            if kind == "same":
                return q, kind
            repost = q if kind else repost
        return (repost, "repost") if repost else (None, None)


FILL = ("deadline", "summary", "field", "funding", "org", "country", "city", "posted")


def merge(old, new, today):
    """Fold a fresh sighting into the stored posting. Returns what changed, in words."""
    changes = []
    own = new["id"] == old["id"]
    was, now = old.get("deadline", ""), new.get("deadline", "")
    if now and was and now != was and own:  # only the board it came from can move its own deadline
        old.setdefault("deadline_moves", []).append({"from": was, "to": now, "seen": today})
        old["deadline"] = now
        old.pop("deadline_from", None)
        changes.append(f"deadline moved {was} -> {now}")
        if old.get("status") == "expired" and now >= today:
            old["status"] = "new"
        if now >= today:
            old.pop("closed", None)
    for k in FILL:
        if new.get(k) and not old.get(k):
            old[k] = new[k]
    if new["url"] != old["url"] and new["url"] not in old.setdefault("also_on", []):
        old["also_on"].append(new["url"])
    old["last_seen"] = today
    if own:
        old.pop("left_board", None)
    return changes
