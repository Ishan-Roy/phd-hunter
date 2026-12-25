#!/usr/bin/env python3
"""Pipeline bookkeeping: scanned postings, the application tracker, contacts, letters, outcomes.

Finding
  new [--keep] [--limit N]                      what the scans found since you last looked
  postings [--all] [--min N] [--country C]      list scanned postings by prefilter score
  show ID                                       full record for one posting
  audit                                         which keywords, queries and boards earn their place; near misses

Deciding
  score ID --dims 4,3,5,3,4,3,4 [--gate NAME]   weighted total from the seven rubric scores; a failed gate caps it at 2.0
  score ID FIT                                  or store a total directly (1.0-5.0). Both take --report PATH --verdict V
  dismiss ID [reason]                           hide a posting from future lists

Applying
  track ID [--status S]                         copy a posting into the tracker
  add --inst I --position P [--url U ...]       add a tracker row by hand
  set TID field=value [...] [--on DATE]         update a tracker row; --on says when it happened
  submit TID [--on DATE]                        you sent it: record the date and keep a copy of the pack
  letter --tid T --referee N [--status S --due D --email E --notes X]
  letters                                       reference letters and who still owes one
  contact --name N --inst I [--role R --email E --tid T --status S --notes X]
  contacts                                      people you wrote to
  list [--status S]                             show the tracker
  due [--days N]                                deadlines, next actions, letters and follow-ups coming up
  ics [--min-fit 3.8]                           write data/deadlines.ics for your calendar app

Learning
  stats                                         funnel, answer times, who has not answered, patterns
  calibrate                                     do higher fit scores lead to more interviews?
  gaps                                          requirements you miss most often, across all reports

Standard library only. Nothing here sends or submits anything.
"""
import argparse
import collections
import datetime as dt
import hashlib
import json
import re
import shutil
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agenda  # noqa: E402
import matching  # noqa: E402
import places  # noqa: E402
import rubric  # noqa: E402
import store  # noqa: E402
from dates import parse_date  # noqa: E402
from store import ADVANCED, OPEN, SENT, STATUSES, days_left  # noqa: E402

CONTACT_STATES = ["drafted", "sent", "followed-up", "replied", "closed"]
LETTER_STATES = ["to ask", "asked", "agreed", "sent", "declined"]
ANSWER_AFTER = 42  # days after which a polite enquiry is fair
MIN_SAMPLE = 5     # decided applications per group before a comparison is worth a sentence


def floor():
    return store.read_json(store.CONFIG, {}).get("min_score_to_keep", 15)


def iso(text, what="date"):
    """A date the user typed, as YYYY-MM-DD. Empty stays empty."""
    if not text:
        return ""
    got = parse_date(text)
    if not got:
        sys.exit(f"Could not read the {what} '{text}'. Write it as YYYY-MM-DD.")
    return got


def deadline_text(p):
    d = days_left(p.get("deadline"))
    return f"{p['deadline']} ({d}d)" if d is not None else "no deadline"


def tracker_row(rows, tid):
    row = next((r for r in rows if r["tid"].lower() == tid.lower()), None)
    return row or sys.exit(f"No tracker row {tid}.")


# ---------- finding ----------

def show_posting(p):
    fit = f"fit {p['fit']:.1f}" if p.get("fit") else "      "
    print(f"{p.get('prefilter', 0):3d} {fit:8s} {p['id']:26s} {p['title'][:70]}")
    print(f"     {p.get('org', '')[:44]} | {p.get('country', '')} | {deadline_text(p)} | {p.get('status')} {' '.join(p.get('flags', []))}")
    extra = [x for x in p.get("signals", []) if not x.startswith("lang-required")]
    extra += [f"{label}: {str(p[key])[:60]}" for key, label in (("salary", "pay"), ("start", "start"), ("places", "places")) if p.get(key)]
    if extra:
        print(f"     {'; '.join(extra)}")
    if p.get("why"):
        print(f"     why: {p['why'][:150]}")


def cmd_new(a):
    """Each posting is shown once: after that it counts as seen. --keep leaves them new."""
    bar = floor()
    with store.edit_postings() as postings:
        fresh = sorted((p for p in postings.values() if p.get("status") == "new"), key=lambda p: -p.get("prefilter", 0))
        clear = [p for p in fresh if p.get("prefilter", 0) >= bar and not store.gated(p)]
        blocked = [p for p in fresh if store.gated(p) and re.search("strong:|medium:", p.get("why", ""))]
        changed = [p for p in postings.values() if p.get("news") and (p.get("fit") or p.get("tid") or p.get("prefilter", 0) >= bar)]
        for heading, group in (("New and promising", clear), ("On topic, but a gate probably blocks you: check before dropping", blocked)):
            print(f"{heading} ({len(group)})")
            for p in group[:a.limit]:
                show_posting(p)
                if not a.keep:
                    p["status"] = "seen"
            if len(group) > a.limit:
                print(f"     ... {len(group) - a.limit} more stay new: run this again")
            print()
        if changed:
            print(f"Changed ({len(changed)})")
            for p in changed:
                print(f"     {p['id']}  {p['title'][:60]}: {p['news']}")
                if not a.keep:
                    p.pop("news")


def cmd_postings(a):
    postings = store.load_postings()
    bar = a.min if a.min is not None else floor()
    rows = [p for p in postings.values()
            if (a.all or p.get("status") in ("new", "seen", "evaluated"))
            and p.get("prefilter", 0) >= bar
            and (not a.country or a.country.lower() in p.get("country", "").lower())]
    rows.sort(key=lambda p: (-(p.get("fit") or 0), -p.get("prefilter", 0)))
    for p in rows[:a.limit]:
        show_posting(p)
    print(f"\n{len(rows)} postings match ({len(postings)} stored).")


def cmd_show(a):
    print(json.dumps(store.find(store.load_postings(), a.id), indent=2, ensure_ascii=False))


def cmd_audit(a):
    """Reads the stored postings only. It suggests; config/search.json is yours to change."""
    cfg, postings = store.load_config(), list(store.load_postings().values())
    if not postings:
        sys.exit("Nothing stored yet: run a scan first.")
    bar = cfg.get("min_score_to_keep", 15)
    texts = {p["id"]: places.fold(" ".join([p["title"], p.get("summary", ""), p.get("field", ""), p.get("ad_digest", "")])) for p in postings}
    good = {p["id"] for p in postings if (p.get("fit") or 0) >= 3.5 or (not p.get("fit") and p.get("prefilter", 0) >= bar)}
    print(f"Keywords ({len(postings)} postings; 'good' = scored 3.5 or more, or not scored yet and at least {bar})")
    idle = []
    for tier, spec in cfg["weights"].items():
        for term in spec["terms"]:
            ids = {pid for pid, text in texts.items() if matching.find(term, text)}
            if ids:
                poor = [p for p in postings if p["id"] in ids and (p.get("status") == "dismissed" or 0 < (p.get("fit") or 0) < 3.5)]
                print(f"  {tier:8s} {term[:30]:30s} {len(ids):4d} postings, {len(ids & good):3d} good" + (f", {len(poor)} you turned down" if poor else ""))
            else:
                idle.append(f"{term.strip()} ({tier})")
    if idle:
        print(f"  never seen so far: {', '.join(idle)}")
    for title, key in (("Search phrases", "query"), ("Boards", "source")):
        groups = collections.defaultdict(list)
        for p in postings:
            groups[p.get(key) or "?"].append(p["id"])
        print(f"\n{title}")
        for name, ids in sorted(groups.items(), key=lambda g: (-len(set(g[1]) & good), -len(g[1]))):
            label = "(boards read as a whole)" if name == "__all__" else name
            print(f"  {label[:40]:40s} {len(ids):4d} postings, {len(set(ids) & good):3d} good")
    near = [p for p in postings if bar - 8 <= p.get("prefilter", 0) < bar and p.get("status") in ("new", "seen") and not store.gated(p)]
    near.sort(key=lambda p: -p["prefilter"])
    print(f"\nNear misses, just below {bar} ({len(near)}). A good one here means a keyword is missing:")
    for p in near[:12]:
        print(f"  {p['prefilter']:3d}  {p['id']:24s} {p['title'][:64]}  [{p.get('why', '')[:60]}]")


# ---------- deciding ----------

def cmd_score(a):
    if a.dims:
        try:
            dims = rubric.parse(a.dims)
        except ValueError as exc:
            sys.exit(str(exc))
        fit, own = rubric.total(dims, a.gate)
    elif a.fit is not None:
        if not 1.0 <= a.fit <= 5.0:
            sys.exit("Fit must be between 1.0 and 5.0.")
        dims, own, fit = None, False, round(min(a.fit, rubric.GATE_CAP) if a.gate else a.fit, 1)
    else:
        sys.exit("Give the seven rubric scores with --dims, or a total.")
    verdict = a.verdict or (f"Blocked: {', '.join(a.gate)}" if a.gate else rubric.band(fit))
    with store.edit_postings() as postings:
        p = store.find(postings, a.id)
        p["fit"], p["verdict"], p["scored"] = fit, verdict, store.today().isoformat()
        if p.get("status") != "tracked":
            p["status"] = "evaluated"
        for key, value in (("report", a.report), ("dims", dims), ("gates_failed", a.gate)):
            if value:
                p[key] = value
            elif key != "report":
                p.pop(key, None)
    if p.get("tid"):
        with store.edit_tracker() as rows:
            for r in rows:
                if r["tid"] == p["tid"]:
                    r["fit"], r["report"] = str(fit), a.report or r.get("report", "")
    print(f"{p['id']}: fit {fit}, {verdict}" + (" (your own weights from profile.yml)" if own else "") + ". Recorded.")


def cmd_dismiss(a):
    print(f"{store.dismiss(a.id, ' '.join(a.reason))} dismissed.")


# ---------- applying ----------

def cmd_track(a):
    tid, message = store.track(a.id, a.status)
    print(message) if tid else sys.exit(message)


def cmd_add(a):
    with store.edit_tracker() as rows:
        known = next((r for r in rows if a.url and r.get("url") == a.url), None)
        if known:
            sys.exit(f"Already in the tracker as {known['tid']}.")
        tid = store.next_tid(rows)
        rows.append({"tid": tid, "added": store.today().isoformat(), "institution": a.inst, "country": a.country,
                     "position": a.position, "url": a.url, "deadline": iso(a.deadline, "deadline"), "status": a.status,
                     "supervisor": a.supervisor, "notes": a.notes})
    print(f"Added {tid}.")


def cmd_set(a):
    with store.edit_tracker(iso(a.on)) as rows:
        row = tracker_row(rows, a.tid)
        for pair in a.pairs:
            key, _, value = pair.partition("=")
            if key not in store.T_FIELDS or key == "tid":
                sys.exit(f"Unknown field '{key}'. Fields: {', '.join(store.T_FIELDS[1:])}")
            if key == "status" and value not in STATUSES:
                sys.exit(f"Unknown status '{value}'. Use one of: {', '.join(STATUSES)}")
            row[key] = iso(value, key) if key in ("deadline", "next_date", "added") else value
    print(f"{row['tid']} updated.")


def record_submission(tid, on, files=()):
    """Bookkeeping after the candidate has sent the application. Freezes what was sent, because drafts keep changing.
    Returns (tracker row, folder of the copy or None, number of files). Raises ValueError and changes nothing if it cannot."""
    row = next((r for r in store.read_csv(store.TRACKER) if r["tid"].lower() == tid.lower()), None)
    if not row:
        raise ValueError(f"No tracker row {tid}.")
    packs = sorted(d for d in store.OUTPUT.glob(f"{row['tid']}-*") if d.is_dir())
    copy, files = None, [Path(f) for f in files]
    if packs:
        files = files or sorted(f for f in packs[0].iterdir() if f.is_file() and not f.name.startswith("."))
        missing = [str(f) for f in files if not f.is_file()]
        if missing:
            raise ValueError(f"Not found: {', '.join(missing)}")
        copy = packs[0] / f"submitted-{on}"
        if copy.exists():
            raise ValueError(f"{copy.relative_to(store.ROOT)} already exists. It is the record of what you sent: move it first if it is wrong.")
        copy.mkdir()
        today = store.today().isoformat()
        lines = [f"{row['tid']}  {row['institution']}: {row['position']}", f"Submitted on {on}. {row.get('url', '')}"]
        lines += [f"Copied on {today}: check that nothing changed in between."] if on != today else []
        lines.append("")
        for f in files:
            shutil.copy2(f, copy / f.name)
            lines.append(f"{hashlib.sha256(f.read_bytes()).hexdigest()[:16]}  {f.stat().st_size:9d}  {f.name}")
        store.write_atomic(copy / "RECORD.txt", "\n".join(lines) + "\n")
    with store.edit_tracker(on) as rows:
        r = tracker_row(rows, tid)
        r["status"] = "applied"
        r["next_action"] = "no answer yet: send a polite enquiry"
        r["next_date"] = (dt.date.fromisoformat(on) + dt.timedelta(days=ANSWER_AFTER)).isoformat()
    return row, copy, len(files)


def cmd_submit(a):
    on = iso(a.on) or store.today().isoformat()
    try:
        row, copy, count = record_submission(a.tid, on, a.files or ())
    except ValueError as exc:
        sys.exit(str(exc))
    print(f"{row['tid']} recorded as applied on {on}." + (f" A copy of {count} file(s) is in {copy.relative_to(store.ROOT)}." if copy
          else f" No folder output/{row['tid']}-* was found, so there is no copy of what you sent."))


def merge_row(rows, same, given, fields):
    """Update the row(s) that `same` accepts with the non-empty values, or add one. Returns (row, was it there?)."""
    known = [r for r in rows if same(r)]
    row = known[-1] if known else {f: "" for f in fields}
    for older in known[:-1]:  # one row per update, from before this was fixed: fold them into one
        for k, v in older.items():
            row[k] = row.get(k) or v
        rows.remove(older)
    row.update({k: v for k, v in given.items() if v})
    if not known:
        rows.append(row)
    return row, bool(known)


def cmd_contact(a):
    name, inst, mail = a.name.strip().lower(), a.inst.strip().lower(), a.email.strip().lower()

    def same(r):
        if a.tid and r.get("tid") and r["tid"].lower() != a.tid.lower():
            return False
        if mail and r.get("email"):
            return r["email"].strip().lower() == mail
        return r.get("name", "").strip().lower() == name and r.get("institution", "").strip().lower() == inst

    with store.edit_csv(store.CONTACTS, store.C_FIELDS) as rows:
        row, known = merge_row(rows, same, {"name": a.name, "role": a.role, "institution": a.inst, "email": a.email,
                                            "tid": a.tid, "channel": a.channel, "notes": a.notes}, store.C_FIELDS)
        status = a.status or row.get("status") or "drafted"
        if status != row.get("status") or a.on:
            row["status"], row["date"] = status, iso(a.on) or store.today().isoformat()
        row["channel"] = row.get("channel") or "email"
    print(f"Contact {'updated' if known else 'saved'}: {row['name']} ({row['status']}).")


def cmd_contacts(a):
    for c in store.contacts():
        print(f"{c['date']}  {c['status']:11s} {c['name'][:28]:28s} {c['role'][:22]:22s} {c['institution'][:28]:28s} {c['tid']}")


def cmd_letter(a):
    tid = tracker_row(store.read_csv(store.TRACKER), a.tid)["tid"]
    with store.edit_csv(store.LETTERS, store.L_FIELDS) as rows:
        row, _ = merge_row(rows, lambda r: r["tid"] == tid and r["referee"].strip().lower() == a.referee.strip().lower(),
                           {"tid": tid, "referee": a.referee, "email": a.email, "due": iso(a.due, "due date"), "notes": a.notes}, store.L_FIELDS)
        row["status"] = a.status or row.get("status") or "to ask"
        if row["status"] == "asked" and not row.get("asked"):
            row["asked"] = iso(a.on) or store.today().isoformat()
    print(f"Letter from {row['referee']} for {tid}: {row['status']}" + (f", due {row['due']}" if row.get("due") else "") + ".")


def cmd_letters(a):
    rows = store.read_csv(store.LETTERS)
    for r in sorted(rows, key=lambda r: (r["status"] in ("sent", "declined"), r["due"] or "9999")):
        print(f"{r['tid']}  {r['status']:9s} {r['referee'][:30]:30s} asked {r['asked'] or '-':10s} due {r['due'] or '-':10s} {r['notes'][:50]}")
    if not rows:
        print("No letters recorded. Add one: ops.py letter --tid A001 --referee \"Name\" --due YYYY-MM-DD")


def cmd_list(a):
    rows = [r for r in store.read_csv(store.TRACKER) if not a.status or r["status"] == a.status]
    for r in rows:
        print(f"{r['tid']}  {r['status']:11s} fit {r.get('fit') or '-':4s} {r['institution'][:30]:30s} {r['position'][:46]:46s} "
              f"{deadline_text(r) if days_left(r.get('deadline')) is not None else '-'}")
        if r.get("next_action"):
            print(f"      next: {r['next_action']} {r.get('next_date', '')}")
    print(f"\n{len(rows)} rows.")


def cmd_due(a):
    items = agenda.load(a.days)
    for d, kind, who, what, _ in items:
        print(f"{d:4d}d  {kind:9s} {who[:36]}: {what[:80]}")
    if not items:
        print(f"Nothing due in the next {a.days} days.")


def cmd_ics(a):
    """Write data/deadlines.ics: import it into any calendar app, or subscribe to the file."""
    def text(s, limit):
        s = re.sub(r"\s+", " ", s)[:limit]
        return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")

    def fold_line(line):  # the format allows 75 bytes per line; a continuation starts with a space
        out, now = [], ""
        for ch in line:
            if len((now + ch).encode()) > 73:
                out.append(now)
                now = " "
            now += ch
        return out + [now]

    def event(uid, day, title, note, alarm_days):
        d = dt.date.fromisoformat(day)
        return ["BEGIN:VEVENT", f"UID:{uid}@phd-hunter", f"DTSTAMP:{store.today().strftime('%Y%m%d')}T000000Z",
                f"DTSTART;VALUE=DATE:{d.strftime('%Y%m%d')}", f"DTEND;VALUE=DATE:{(d + dt.timedelta(days=1)).strftime('%Y%m%d')}",
                "SUMMARY:" + text(title, 120), "DESCRIPTION:" + text(note, 400),
                "BEGIN:VALARM", "ACTION:DISPLAY", f"TRIGGER:-P{alarm_days}D", "DESCRIPTION:" + text(title, 80), "END:VALARM", "END:VEVENT"]

    def ahead(day):
        return (days_left(day) or 0) >= 0 and days_left(day) is not None

    lines, tracked = [], set()
    for r in store.read_csv(store.TRACKER):
        tracked.add(r.get("url"))
        if r["status"] in OPEN and ahead(r.get("deadline")):
            lines += event(r["tid"], r["deadline"], f"PhD deadline: {r['institution']} ({r['tid']})",
                           f"{r['position']} | fit {r.get('fit') or '-'} | {r.get('url', '')}", 3)
        if r.get("next_action") and ahead(r.get("next_date")):
            lines += event(r["tid"] + "-next", r["next_date"], f"{r['tid']}: {r['next_action']}", r["institution"], 1)
    for i, t in enumerate(store.read_csv(store.LETTERS)):
        if t["status"] not in ("sent", "declined") and ahead(t.get("due")):
            lines += event(f"{t['tid']}-letter-{i}", t["due"], f"Letter due: {t['referee']} ({t['tid']})", f"Status: {t['status']}", 7)
    for pid, p in store.load_postings().items():
        if (p.get("fit") or 0) >= a.min_fit and p["url"] not in tracked and ahead(p.get("deadline")):
            lines += event(pid, p["deadline"], f"PhD deadline (not tracked, fit {p['fit']}): {p.get('org', '')}", f"{p['title']} | {p['url']}", 5)
    whole = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//phd-hunter//EN", "X-WR-CALNAME:PhD deadlines"] + lines + ["END:VCALENDAR"]
    out = store.DATA / "deadlines.ics"
    store.write_atomic(out, "\r\n".join(part for line in whole for part in fold_line(line)) + "\r\n")
    print(f"Wrote {out.relative_to(store.ROOT)} with {lines.count('BEGIN:VEVENT')} events.")


# ---------- learning ----------

def answer_times():
    """({tid: day it was sent}, {tid: days until the first answer}) from the logged status changes."""
    sent, answered = {}, {}
    for h in store.read_csv(store.HISTORY):
        if h["to"] == "applied":
            sent.setdefault(h["tid"], h["date"])
        elif h["to"] in ("interview", "offer", "rejected") and h["tid"] in sent and h["tid"] not in answered:
            answered[h["tid"]] = (dt.date.fromisoformat(h["date"]) - dt.date.fromisoformat(sent[h["tid"]])).days
    return sent, answered


def cmd_stats(a):
    """Funnel and patterns: where applications stop, and what the outcomes have in common."""
    rows = store.read_csv(store.TRACKER)
    if not rows:
        sys.exit("The tracker is empty.")
    print("Funnel")
    for s in STATUSES:
        n = sum(r["status"] == s for r in rows)
        if n:
            print(f"  {s:11s} {n:3d}  {'#' * n}")
    log = store.read_csv(store.HISTORY)
    reached = {h["tid"] for h in log if h["to"] in ADVANCED} | {r["tid"] for r in rows if r["status"] in ADVANCED}  # an interview, then a no, still counts
    out = [r for r in rows if r["status"] in SENT]
    heard, advanced = [r for r in out if r["status"] != "applied"], [r for r in out if r["tid"] in reached]
    if out:
        print(f"\nSubmitted {len(out)}; answered {len(heard)}; reached an interview or beyond {len(advanced)}.")
    sent, answered = answer_times()
    if answered:
        days = sorted(answered.values())
        print(f"Time to a first answer: {statistics.median(days):.0f} days in the middle, from {days[0]} to {days[-1]} (n={len(days)}).")
    waiting = [(-days_left(sent[r["tid"]]), r) for r in rows if r["status"] == "applied" and r["tid"] in sent]
    if waiting:
        print("\nWaiting for an answer")
        for n, r in sorted(waiting, key=lambda w: -w[0]):
            print(f"  {n:3d} days  {r['tid']} {r['institution'][:40]}" + ("  (a polite enquiry is fair now)" if n >= ANSWER_AFTER else ""))
    if out:
        print("\nBy country (submitted / reached an interview / rejected)")
        for c in sorted({r["country"] or "?" for r in out}):
            group = [r for r in out if (r["country"] or "?") == c]
            print(f"  {c:16s} {len(group)} / {sum(r['tid'] in reached for r in group)} / {sum(r['status'] == 'rejected' for r in group)}")
    people = store.contacts()
    if people:
        wrote = [c for c in people if c["status"] != "drafted"]
        print(f"\nOutreach: {len(wrote)} people written to, {sum(c['status'] == 'replied' for c in wrote)} replied.")
        known = {c["tid"] for c in wrote if c.get("tid")}
        first = [r for r in out if r["tid"] in known]
        if first:
            print(f"Applications with contact: {sum(r['tid'] in reached for r in first)} of {len(first)} reached an interview; "
                  f"without: {sum(r['tid'] in reached for r in out if r not in first)} of {len(out) - len(first)}.")
    if len(out) < MIN_SAMPLE:
        print(f"\nFewer than {MIN_SAMPLE} submitted applications: too few to read a pattern from.")


def cmd_calibrate(a):
    """Compares fit scores with outcomes. It never changes a score or a weight."""
    rows = [r for r in store.read_csv(store.TRACKER) if r["status"] in SENT and r.get("fit")]
    if not rows:
        sys.exit("No submitted applications with a fit score yet.")
    reached = {h["tid"] for h in store.read_csv(store.HISTORY) if h["to"] in ADVANCED} | {r["tid"] for r in rows if r["status"] in ADVANCED}
    groups = collections.OrderedDict((name, []) for _, name in rubric.BANDS)
    for r in rows:
        groups[rubric.band(float(r["fit"]))].append(r)
    print("Fit band          submitted  interview  rejected  waiting")
    decided = {}
    for name, group in groups.items():
        yes = sum(r["tid"] in reached for r in group)
        no = sum(r["status"] == "rejected" and r["tid"] not in reached for r in group)
        decided[name] = (yes, yes + no)
        print(f"{name:17s} {len(group):9d}  {yes:9d}  {no:8d}  {len(group) - yes - no:7d}")
    enough = {n: yes / total for n, (yes, total) in decided.items() if total >= MIN_SAMPLE}
    if len(enough) < 2:
        print(f"\nToo early to say whether the score predicts anything: that needs at least {MIN_SAMPLE} decided applications in two bands.")
        return
    rates = list(enough.values())
    better = all(x >= y for x, y in zip(rates, rates[1:])) and rates[0] > rates[-1]
    print("\n" + ", ".join(f"{n}: {decided[n][0]} of {decided[n][1]}" for n in enough) + ". " +
          ("Higher scores went further, so the ranking is doing its job." if better else
           "Higher scores did not go further. Look at which dimension misleads (compare the reports), then adjust rubric_weights in profile.yml yourself."))


STOP = set("""with and for the from into your you our are have has will able good very strong excellent solid relevant experience knowledge degree
skills ability working work written spoken required requirement proven demonstrated interest related field such other preferably""".split())


def requirement_gaps(folder):
    """[(requirement, "gap" or "partly", report name)] from the requirement tables that evaluate writes."""
    found = []
    for path in sorted(folder.glob("*.md")) if folder.exists() else []:
        part = re.search(r"^##\s*D\..*?$(.*?)(?=^## |\Z)", path.read_text(encoding="utf-8"), re.M | re.S)
        for line in (part.group(1) if part else "").splitlines():
            cells = [c.strip(" *`") for c in line.strip().strip("|").split("|")]
            verdict = re.match(r"(gap|partly|partial|not met)\b", cells[1], re.I) if line.strip().startswith("|") and len(cells) >= 2 else None
            if verdict:
                found.append((cells[0], "partly" if verdict.group(1).lower().startswith("part") else "gap", path.name))
    return found


def cmd_gaps(a):
    found = requirement_gaps(store.REPORTS)
    blocked = collections.Counter(f.replace("gate-language-", "").capitalize() for p in store.load_postings().values()
                                  if p.get("prefilter", 0) + 15 >= floor() for f in p.get("flags", []) if f.startswith("gate-language-"))
    if blocked:
        print("Languages asked for in on-topic adverts that you do not list: " + ", ".join(f"{k} {n}" for k, n in blocked.most_common(6)) + "\n")
    if not found:
        print("No requirement tables with gaps in reports/ yet. /evaluate writes them.")
        return
    words = collections.defaultdict(set)
    for i, (need, _, report) in enumerate(found):
        for w in set(re.findall(r"[a-z][a-z+#-]{3,}", places.fold(need))) - STOP:
            words[w].add(i)
    print(f"{len(found)} requirements not fully met, in {len({f[2] for f in found})} report(s).\n")
    shown = set()
    for w, ids in sorted(words.items(), key=lambda x: (-len({found[i][2] for i in x[1]}), x[0])):
        reports = {found[i][2] for i in ids}
        if len(reports) < 2 or ids <= shown:
            continue
        shown |= ids
        print(f"{w}: {len(reports)} reports")
        for i in sorted(ids):
            print(f"    {found[i][1]:6s} {found[i][0][:80]}  ({found[i][2]})")
    rest = [f for i, f in enumerate(found) if i not in shown]
    if rest:
        print("\nOnce each:" if shown else "Nothing repeats yet. Once each:")
        for need, verdict, report in rest[:20]:
            print(f"    {verdict:6s} {need[:80]}  ({report})")


# ---------- command line ----------

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="command")

    def command(name, fn, *texts, **choices):
        """A subcommand; `texts` are plain --options that default to ''."""
        s = sub.add_parser(name)
        for opt in texts:
            s.add_argument(f"--{opt}", default="", choices=choices.get(opt))
        s.set_defaults(fn=fn)
        return s

    s = command("new", cmd_new); s.add_argument("--keep", action="store_true"); s.add_argument("--limit", type=int, default=15)
    s = command("postings", cmd_postings, "country"); s.add_argument("--all", action="store_true"); s.add_argument("--min", type=int); s.add_argument("--limit", type=int, default=40)
    s = command("show", cmd_show); s.add_argument("id")
    command("audit", cmd_audit)
    s = command("score", cmd_score, "dims", "report", "verdict"); s.add_argument("id"); s.add_argument("fit", type=float, nargs="?")
    s.add_argument("--gate", action="append", default=[], help="a gate that failed (repeatable)")
    s = command("dismiss", cmd_dismiss); s.add_argument("id"); s.add_argument("reason", nargs="*")
    s = command("track", cmd_track); s.add_argument("id"); s.add_argument("--status", default="shortlisted", choices=STATUSES)
    s = command("add", cmd_add, "country", "url", "deadline", "supervisor", "notes"); s.add_argument("--inst", required=True)
    s.add_argument("--position", required=True); s.add_argument("--status", default="discovered", choices=STATUSES)
    s = command("set", cmd_set, "on"); s.add_argument("tid"); s.add_argument("pairs", nargs="+")
    s = command("submit", cmd_submit, "on"); s.add_argument("tid"); s.add_argument("--files", nargs="*", help="what you uploaded, when it is not the whole folder")
    s = command("letter", cmd_letter, "email", "due", "notes", "on", "status", status=LETTER_STATES)
    s.add_argument("--tid", required=True); s.add_argument("--referee", required=True)
    command("letters", cmd_letters)
    s = command("contact", cmd_contact, "role", "email", "tid", "notes", "channel", "on", "status", status=CONTACT_STATES)
    s.add_argument("--name", required=True); s.add_argument("--inst", required=True)
    command("contacts", cmd_contacts)
    command("list", cmd_list, "status")
    s = command("due", cmd_due); s.add_argument("--days", type=int, default=14)
    s = command("ics", cmd_ics); s.add_argument("--min-fit", type=float, default=3.8)
    command("stats", cmd_stats)
    command("calibrate", cmd_calibrate)
    command("gaps", cmd_gaps)

    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
