# Mode: status

Tracker overview, deadlines, follow-ups and outcomes. Input: an optional
update in plain words ("A003 rejected", "sent the email to Prof X").

0. If the candidate used the buttons on the dashboard's shortlist and pressed
   Export, run `python3 scripts/dashboard.py` first: it brings "I applied" and
   "Save" into the tracker and prints what it did. Repeat those lines, and any
   line starting with `!`, to the candidate.
1. Apply any update with `python3 scripts/ops.py set <tid> ... --on <date>`
   (`--on` is the day it happened, so answer times are right; `ops.py submit
   <tid>` when an application went out). Statuses:
   discovered, evaluated, shortlisted, contacted, drafting, applied, interview,
   offer, accepted, rejected, withdrawn, expired, skipped, unverified. People:
   `ops.py contact ... --status sent|followed-up|replied`; reference letters:
   `ops.py letter ... --status asked|agreed|sent`. Confirm what changed.
2. Run `python3 scripts/ops.py list`, `python3 scripts/ops.py due --days 21`,
   `python3 scripts/ops.py letters`, `python3 scripts/ops.py stats` and
   `python3 scripts/alive.py` (flags positions that closed or cannot be read).
3. Rows marked `unverified` were inferred, not confirmed. Ask once what
   actually happened and update them.
4. Report briefly:
   - **This week:** deadlines and next actions in date order
   - **Waiting:** applied with no answer, with days elapsed; suggest a polite
     enquiry only after the stated decision date, or after 4-6 weeks
   - **Follow-ups due:** outreach sent 7-10 working days ago with no reply
   - **Letters:** referees who have not sent theirs, nearest deadline first
   - **Funnel:** counts by status
5. After three or more rejections, look for a pattern (`ops.py gaps` lists the
   requirements missed most often, `ops.py calibrate` compares fit scores with
   outcomes; neither changes anything) and say what to change: targeting, the
   letter's angle, or a gap to close. Say so when the numbers are too small. If the pattern points at
   the search itself, propose edits to `config/search.json`.
   An application in `offer`: suggest the `offer` mode.
6. If saved mail is waiting in `data/inbox/mail/`, run the `inbox` mode first.
7. Run `python3 scripts/dashboard.py` and `python3 scripts/ops.py ics`; point
   to `dashboard.html`, `data/deadlines.ics`, and `python3 scripts/tui.py` for
   the terminal view.
