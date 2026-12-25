#!/usr/bin/env python3
"""Check a draft against the master CV before it goes anywhere.

    python3 scripts/verify.py output/A008-example/cv.md
    python3 scripts/verify.py output/A008-example/           # every .md in the pack
    python3 scripts/verify.py letter.md --also reports/example-university.md data/ads/<id>.txt

Flags anything in the draft that cannot be traced to profile/cv.md (or to the
files given with --also, for facts about the position and the people):

  numbers      every figure, year, grade, percentage and amount
  names        capitalised names and acronyms (people, tools, methods, places)
  languages    any language and level
  claims       phrases a CV must back up (published, first author, fluent, award ...)
  copied       five or more words in a row taken from the advert (give it with
               --also, or keep it in the pack as advert.txt)
  unfinished   leftover [CHECK ...], CONFIRM, TODO or [placeholder] marks
  too long     more words than the limit the draft states in a note line:
                   > limit: 500 words        (or: > limit: 3000 characters)

A flag is a question, not a verdict: the item may be phrased differently in
the CV, or belong to the position. But nothing flagged should be sent before a
human has looked at it. Exit code 1 when there are flags.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mdlite  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LANGS = ("english|dutch|german|french|spanish|italian|portuguese|swedish|norwegian|danish|finnish|polish|czech|greek|"
         "turkish|arabic|hindi|bengali|urdu|mandarin|chinese|japanese|korean|russian|ukrainian|persian|hebrew")
CLAIMS = (r"publish\w*|peer[- ]reviewed|first[- ]author|co[- ]author\w*|journal article|conference paper|"
          r"award\w*|prize|scholarship|fellowship|cum laude|distinction|top \d+ ?%|ranked|fluent|native|certified|patent\w*")
COMMON = set("""I The A An In At On For With And Or But My We Our This That These Those It He She They You Your As By
From To Of If When While After Before During Since Because Although However Therefore Also Then There Here Dear Kind
Regards Sincerely Yours Thank Thanks Best Please Why What How Who Where Which January February March April May June
July August September October November December Monday Tuesday Wednesday Thursday Friday Saturday Sunday PhD MSc BSc
BA MA BTech MPhil CV Professor Prof Dr Mr Ms Mrs University Department Faculty School Institute Centre Center Group
Committee Selection Members Application Position Research Researcher Doctoral Candidate Programme Program Project
Summary Education Experience Skills Languages References Publications Projects Certifications Thesis Supervisor
Supervisors Europe European EU Not No Yes One Two Three Four Five Six Seven Eight Nine Ten First Second Third
Subject Re Attached Enclosed Motivation Letter Cover Personal Statement Proposal Outline Introduction Method Methods
Plan Contribution Background Problem Question Questions Design Relevance Fit Year Phase Section""".split())


def norm(s):
    return re.sub(r"\s+", " ", s.lower())


def numbers(text):
    """Figures as written, plus a digits-only form so 21 million / 21,000,000 / €40.4M compare loosely."""
    found = set()
    for m in re.finditer(r"(?<![\w.])(\d[\d.,]*\d|\d)(?![\w])", text):
        raw = m.group(1).strip(".,")
        if raw:
            found.add(raw)
    return found


def names(text):
    out = set()
    for m in re.finditer(r"\b(?:[A-Z][\w'’-]+|[A-Z]{2,}[\w-]*)(?:[ -](?:[A-Z][\w'’-]+|[A-Z]{2,}[\w-]*|of|for|and|de|van|von|der))*", text):
        phrase = re.sub(r"(?:[ -](?:of|for|and|de|van|von|der))+$", "", m.group(0).strip())
        words = [w for w in re.split(r"[ -]", phrase) if w not in ("of", "for", "and", "de", "van", "von", "der")]
        if not words or all(w in COMMON for w in words):
            continue
        out.add(phrase)
    return out


SMALL = set("""a an the and or but of in on at to for from by with as is are was were be been will would can may that this these those it its we our you your
i my me they their who which what how not no any all more most such than then also into through about between within across during""".split())


def is_advert(name):
    return "/ads/" in str(name).replace("\\", "/") or Path(str(name)).stem.lower().startswith("advert")


def copied(body, advert, own):
    """Runs of five or more words that stand in the advert too. Names, titles, quotes and the
    candidate's own CV wording do not count: those have to be the same."""
    body = re.sub(r"[\"“”„«»][^\"“”„«»\n]{3,200}[\"“”„«»]", " . ", body)
    token = r"[^\W_]+(?:['’-][^\W_]+)*"
    shared = {tuple(w[i:i + 5]) for w in [re.findall(token, advert.lower())] for i in range(len(w) - 4)}
    known = " ".join(re.findall(token, own.lower()))
    runs = []
    for sentence in re.split(r"[.!?:;\n]\s", body):
        words, i = re.findall(token, sentence), 0
        low = [w.lower() for w in words]
        while i <= len(low) - 5:
            if tuple(low[i:i + 5]) not in shared:
                i += 1
                continue
            end = i + 5
            while end < len(low) and tuple(low[end - 4:end + 1]) in shared:
                end += 1
            run = words[i:end]
            telling = [w for w in run if w.lower() not in SMALL and w[0].islower()]
            if len(telling) >= 3 and " ".join(low[i:end]) not in known:
                runs.append(" ".join(run))
            i = end
    return runs


def check(draft, sources):
    text = draft.read_text(encoding="utf-8")
    body = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith(">"))  # quoted notes are not claims
    src = "\n".join(sources.values())
    src_norm, src_digits = norm(src), re.sub(r"[^\d]", " ", src)
    src_numbers = numbers(src)
    flags = []

    def where(needle):
        for i, line in enumerate(body.splitlines(), 1):
            if needle in line:
                return i, line.strip()[:110]
        return 0, ""

    for n in sorted(numbers(body)):
        if n in src_numbers or n.replace(",", "") in src_digits.split() or n.replace(".", "").replace(",", "") in src_digits.split():
            continue
        if re.fullmatch(r"[1-9]|1\d|2\d|3[01]", n):  # small counts and day-of-month: too noisy to flag
            continue
        line, ctx = where(n)
        flags.append(("number", n, line, ctx))

    for name in sorted(names(body), key=len, reverse=True):
        if norm(name) in src_norm:
            continue
        parts = [w for w in re.split(r"[ -]", name) if w not in COMMON and len(w) > 2 and w[0].isupper()]
        missing = [w for w in parts if norm(w) not in src_norm]
        if not missing:
            continue
        line, ctx = where(name)
        if line and not any(f[1] in name or name in f[1] for f in flags if f[0] == "name"):
            flags.append(("name", name, line, ctx))

    for m in re.finditer(rf"\b({LANGS})\b(?:\s*\(([^)]{{1,25}})\))?", body, flags=re.I):
        lang, level = m.group(1), re.sub(r"^(?:both|each|all)\s+", "", (m.group(2) or "").strip())
        if lang.lower() not in src_norm:
            line, ctx = where(m.group(0))
            flags.append(("language", m.group(0), line, ctx))
        elif level and not re.search(rf"{lang}\W{{0,3}}\(?[^)\n]{{0,40}}{re.escape(level.lower())}", src_norm, flags=re.I):
            line, ctx = where(m.group(0))
            flags.append(("language level", m.group(0), line, ctx))

    for m in re.finditer(rf"\b({CLAIMS})\b", body, flags=re.I):
        word = m.group(1).lower()
        stem = re.sub(r"(ed|ing|s|ations?)$", "", word)[:7]
        if stem not in src_norm:
            line, ctx = where(m.group(0))
            flags.append(("claim", m.group(0), line, ctx))
    # A CV that says there are no publications makes any publication wording a red flag.
    if re.search(r"publications?\W{0,60}none|publications:\s*0\b", src_norm):
        for m in re.finditer(r"\b(published|publication record|co-?authored|(?:my|our|a|two|three|several) (?:\w+ )?(?:papers?|articles?)|papers? (?:at|in) [A-Z])", body, flags=re.I):
            line, ctx = where(m.group(0))
            flags.append(("publication", m.group(0), line, ctx))
    advert = "\n".join(content for name, content in sources.items() if is_advert(name))
    flat = re.sub(r"[*_#`|]", "", body)
    for run in copied(flat, advert, "\n".join(c for name, c in sources.items() if not is_advert(name))) if advert else []:
        start = " ".join(run.split()[:3])
        line = next((i for i, l in enumerate(flat.splitlines(), 1) if start in l), 0)
        flags.append(("copied", run, line, "in the advert's words: say it in your own"))
    for m in re.finditer(r"\[(?:CHECK|TODO)[^\]]*\]?|\b(?:CONFIRM|TODO|TBD|XXX+)\b|\[(?![^\]]*\]\()[A-Z][^\]\d]{2,40}\]", body):
        line, ctx = where(m.group(0))
        flags.append(("unfinished", m.group(0), line, ctx))
    limit = re.search(r"^\s*>\s*limit:\s*([\d.,]+)\s*(word|char)", text, re.I | re.M)
    if limit:
        most, unit = int(re.sub(r"\D", "", limit.group(1))), limit.group(2).lower()
        size = mdlite.words(text) if unit == "word" else len(re.sub(r"\s+", " ", flat).strip())
        if size > most:
            flags.append(("too long", f"{size} {unit}s, limit {most}", 0, f"cut {size - most}"))
    seen, unique = set(), []
    for f in flags:
        if (f[0], f[1]) not in seen:
            seen.add((f[0], f[1]))
            unique.append(f)
    return unique


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("draft", help="a Markdown draft, or a pack folder")
    ap.add_argument("--also", nargs="*", default=[], help="extra sources of truth for this draft: the report, the saved advert")
    ap.add_argument("--cv", default=str(ROOT / "profile" / "cv.md"))
    a = ap.parse_args()

    cv = Path(a.cv)
    if not cv.exists():
        sys.exit(f"{cv} not found. Run setup first.")
    sources = {"cv": cv.read_text(encoding="utf-8")}
    profile = cv.parent / "profile.yml"
    if profile.exists():
        sources["profile"] = profile.read_text(encoding="utf-8")
    for extra in a.also:
        sources[extra] = Path(extra).read_text(encoding="utf-8", errors="ignore")

    target = Path(a.draft)
    kept = (target if target.is_dir() else target.parent) / "advert.txt"
    if kept.exists():
        sources.setdefault(str(kept), kept.read_text(encoding="utf-8", errors="ignore"))
    skip = ("checklist.md", "interview-prep.md", "referee-note.md")
    drafts = sorted(p for p in target.glob("*.md") if p.name not in skip) if target.is_dir() else [target]
    if not drafts:
        sys.exit("No drafts found.")
    total = 0
    for draft in drafts:
        flags = check(draft, sources)
        total += len(flags)
        print(f"\n{draft}: {len(flags)} item(s) to look at ({mdlite.words(draft.read_text(encoding='utf-8'))} words; checked against {', '.join(sources)})")
        for kind, item, line, ctx in sorted(flags, key=lambda f: f[2]):
            print(f"  line {line:3d}  {kind:14s} {item[:40]:40s} | {ctx}")
    if total:
        print(f"\n{total} item(s) to check. For each: fix the draft, add the fact to profile/cv.md if it is true, "
              "or pass the report and advert with --also if it is about the position.")
    else:
        print("\nEvery number, name, language and claim traces back to the sources."
              + ("" if any(map(is_advert, sources)) else " Wording copied from the advert was not checked: add it with --also."))
    sys.exit(1 if total else 0)


if __name__ == "__main__":
    main()
