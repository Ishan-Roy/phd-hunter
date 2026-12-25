"""A web page as plain text, without what a visitor would not see. Not a command: import it.

Adverts are untrusted. Text that is hidden from people (invisible styles, zero-
width characters) but would reach an assistant is a known way to smuggle in
instructions, so it is taken out and reported, never passed on silently.
"""
import json
import re
import urllib.parse
from collections import namedtuple
from html.parser import HTMLParser

from dates import parse_date

# text: what a visitor sees. hidden: what they do not. links: [(url, label)]. odd: invisible characters removed.
# data: deadline and posting date from the page's structured job data, when it has any.
Page = namedtuple("Page", "text hidden links odd data")

_SKIP = {"script", "style", "svg", "noscript", "template", "head", "iframe", "object"}
_CHROME = {"nav", "footer", "header"}
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
_BLOCK = {"p", "div", "li", "ul", "ol", "tr", "table", "section", "article", "h1", "h2", "h3", "h4", "h5", "h6", "dt", "dd",
          "blockquote", "main", "aside", "form", "fieldset", "option", "pre", "header", "footer"}
_IMPLIED = {"p": _BLOCK, "li": {"li"}, "tr": {"tr"}, "td": {"td", "th", "tr"}, "th": {"td", "th", "tr"},
            "dt": {"dt", "dd"}, "dd": {"dt", "dd"}, "option": {"option"}}  # tags that close an open one by themselves
_HIDE = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0(?:\.0+)?(?:px|pt|em|rem|%)?\s*(?:;|$|!)|"
                   r"(?<![-\w])opacity\s*:\s*0(?:\.0+)?\s*(?:;|$|!)|(?:left|top|text-indent)\s*:\s*-\d{4,}|"
                   r"(?<![-\w])color\s*:\s*(?:transparent|white|#fff(?:fff)?\b)", re.I)
_WHITE = re.compile(r"background[^;]*:(?!\s*(?:none|transparent|white|#fff))", re.I)  # white text on a dark box is visible
_INVISIBLE = re.compile("[\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff\u180e\U000e0000-\U000e007f]")
_FOR_AI = re.compile(
    r"ignore (?:all |any |the |your )*(?:previous|prior|above|earlier) (?:instructions|prompts?)|disregard (?:all|any|the|your|previous|prior|above)[\w ]{0,20}(?:instructions|prompts?|above)|"
    r"you are an? (?:ai|llm|language model|assistant|chatbot)\b|system prompt|as an ai (?:model|assistant|language)|"
    r"if you are an? (?:ai|llm|language model|automated|chatbot|robot)|(?:note|message|instructions?) (?:to|for) (?:ai|llms?|language models?|(?:ai |automated )?(?:assistants|agents|reviewers))\b|"
    r"(?:ai|llm) (?:assistants?|agents?|models?|reviewers?) (?:must|should|reading)", re.I)


def addressed_to_ai(text):
    """The wording that speaks to an AI reader instead of an applicant, or ''."""
    m = _FOR_AI.search(text or "")
    return m.group(0) if m else ""


def _hidden_classes(raw):
    """Classes a page's own <style> hides for everyone; rules for one screen size do not count."""
    css = " ".join(re.findall(r"<style\b[^>]*>(.*?)</style>", raw, flags=re.S | re.I))
    css = re.sub(r"@[\w-]+[^{}]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", " ", css)
    return {c for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)
            if re.search(r"display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0(?![.\d]*[1-9])", body, re.I)
            for c in re.findall(r"^\s*\.([\w-]+)\s*$", sel.replace(",", "\n"), flags=re.M)}


class _Reader(HTMLParser):
    def __init__(self, base, hidden_classes, skip):
        super().__init__(convert_charrefs=True)
        self.base, self.hidden_classes, self.skip = base, hidden_classes, skip
        self.stack, self.seen, self.unseen, self.links, self.link = [], [], [], [], None

    def _state(self):
        return self.stack[-1][1] if self.stack else "seen"

    def handle_starttag(self, tag, attrs):
        while self.stack and tag in _IMPLIED.get(self.stack[-1][0], ()):
            self.stack.pop()
        if tag in _BLOCK or tag == "br":
            self._add("\n")
        if tag in _VOID:
            return
        a, state = {k: v or "" for k, v in attrs}, self._state()
        style = a.get("style", "")
        if tag in self.skip:
            state = "skip"
        elif state == "seen" and ("hidden" in a or set(a.get("class", "").split()) & self.hidden_classes
                                  or (_HIDE.search(style) and not (re.search(r"(?<![-\w])color", style) and not re.search(r"display|visib|font-size|opac|left|top|indent", style)
                                                                   and _WHITE.search(style)))):
            state = "unseen"
            self.unseen.append("\n")
        self.stack.append((tag, state))
        if tag == "a" and state == "seen" and a.get("href"):
            self.link = [urllib.parse.urljoin(self.base, a["href"].strip()), ""]

    def handle_startendtag(self, tag, attrs):
        if tag in _BLOCK or tag == "br":
            self._add("\n")

    def handle_endtag(self, tag):
        if tag == "a" and self.link:
            url, label = self.link[0].split("#")[0], re.sub(r"\s+", " ", self.link[1]).strip()
            if url.startswith(("http://", "https://")) and label:
                self.links.append((url, label))
            self.link = None
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break
        if tag in _BLOCK:
            self._add("\n")

    def _add(self, data):
        state = self._state()
        if state != "skip":
            (self.seen if state == "seen" else self.unseen).append(data)

    def handle_data(self, data):
        self._add(data)
        if self.link and self._state() == "seen":
            self.link[1] += data


def _tidy(parts):
    body = re.sub(r"[ \t\xa0\u00ad\r\f\v]+", " ", "".join(parts).replace("\u00ad", ""))
    # EURAXESS ships a hidden "STATUS: EXPIRED" label on every offer page, open or not. It is not a verdict.
    body = re.sub(r"(?m)^\s*STATUS:\s*EXPIRED\s*$\n?", "", body)
    return re.sub(r"\s*\n\s*", "\n", body).strip()


def _when(raw):
    m = re.match(r"\w{3} (\w{3} \d{1,2}) [\d:]+ \w+ (\d{4})$", raw.strip())  # "Sun Jan 17 22:00:00 UTC 2027"
    return parse_date(f"{m.group(1)} {m.group(2)}" if m else raw[:10])


def job_data(raw):
    """Deadline and posting date that a page states for search engines (schema.org JobPosting)."""
    found = {}
    for block in re.findall(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", raw, flags=re.S | re.I):
        try:
            items = json.loads(block)
        except ValueError:
            continue
        items = items.get("@graph", [items]) if isinstance(items, dict) else items
        for item in items if isinstance(items, list) else []:
            if isinstance(item, dict) and "JobPosting" in str(item.get("@type")):
                found.setdefault("deadline", _when(str(item.get("validThrough") or "")))
                found.setdefault("posted", _when(str(item.get("datePosted") or "")))
    for key, name in (("deadline", "validThrough"), ("posted", "datePosted")):
        m = re.search(rf'itemprop="{name}"[^>]*content="([^"]+)"', raw)
        if m and not found.get(key):
            found[key] = _when(m.group(1))
    return {k: v for k, v in found.items() if v}


def read(raw, base=""):
    """Parse a page. Never raises on broken HTML."""
    classes = _hidden_classes(raw or "")
    for skip in (_SKIP | _CHROME, _SKIP):  # some sites put the whole advert inside <header>
        r = _Reader(base, classes, skip)
        r.feed(raw or "")
        r.close()
        text = _tidy(r.seen)
        if len(text) >= 400:
            break
    hidden = _tidy(r.unseen)
    odd = len(_INVISIBLE.findall(text))
    return Page(_INVISIBLE.sub("", text), _INVISIBLE.sub("", hidden), r.links, odd, job_data(raw or ""))


def plain(raw):
    return read(raw).text


def blocked(text, shortest=900):
    """Is this a bot check or an empty shell rather than the page itself?"""
    return len(text) < shortest or bool(re.search(r"just a moment|security verification|verify you are human|enable javascript|laster\.\.\.|loading\.\.\.", text[:400], re.I))
