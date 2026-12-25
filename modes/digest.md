# Mode: digest

The routine check, short enough to run every few days or on a schedule.
No input.

0. If there may be an export from the dashboard's shortlist, run
   `python3 scripts/dashboard.py` first and mention what it brought in.
1. `python3 scripts/scan.py`, then `python3 scripts/watch.py` if there is a
   watch list, then `python3 scripts/enrich.py`.
   (Skip the browser-collected boards unless a browser tool is at hand.)
2. `python3 scripts/ops.py new`, `python3 scripts/ops.py due --days 14` and
   `python3 scripts/alive.py`.
3. Report in under 25 lines:
   - **New and promising:** up to 8 from `ops.py new`: title, institution,
     country, deadline, one line on why. Deadlines inside 10 days first.
   - **Blocked but on-topic:** up to 3 stopped by a gate flag.
   - **Changed:** moved deadlines and adverts that left their board.
   - **Due:** deadlines, actions, letters still missing, follow-ups.
   - **Board health:** only what the scan warned about.
4. Recommend at most two things to do next (usually `evaluate <id>` on the
   best new posting, or the nearest deadline).
5. `python3 scripts/dashboard.py`.

If nothing new clears the bar, say so in one line. Do not pad.
