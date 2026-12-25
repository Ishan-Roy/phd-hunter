# Mode: scan

Find new positions. Input: optional extra keywords or a country to focus on.

1. Run `python3 scripts/scan.py` in the background. It sweeps every enabled
   board side by side and takes one to three minutes. For extra keywords run it
   a second time with `--query "<kw>"`. `--boards` lists the boards.
2. **Academic Positions** blocks scripts but loads in a browser. If
   `sources.academicpositions.enabled` is true in `config/search.json` and a
   browser tool is available: open `https://academicpositions.com/find-jobs`,
   run the JavaScript printed by `python3 scripts/collector.py academicpositions`
   in that tab, save the returned advert lines (everything after the first log
   line) to `data/inbox/academicpositions.txt`, then
   `python3 scripts/import_postings.py data/inbox/academicpositions.txt`.
   If the page shows a verification check, ask the candidate to complete it
   themselves; never work around it. With no browser tool, skip this and say so.
   Importing while the scan runs is safe: neither overwrites the other.
3. `python3 scripts/watch.py`, if there is a watch list, for the group pages
   the candidate follows (`modes/watch.md`).
4. While the scan runs, cover what no script reaches, read-only, by web
   search or browser: vacancy pages in the candidate's preferred countries that
   are not among the boards (Copenhagen, DTU, Aarhus and other Danish
   universities, KU Leuven, Luxembourg, TU Wien, CNRS, Campus France), national
   funder calls, and the mailing lists and society job pages of their field.
   Search for the themes in
   `profile/profile.yml`. Add each real, open, funded doctoral post with
   `python3 scripts/ops.py add --inst ... --position ... --country ... --url ... --deadline YYYY-MM-DD`.
5. When the scan finishes, read its output. Pass on what it says about boards:
   "did not answer" means try later; "nothing found, but N on <date>" means the
   parser needs fixing (`docs/ADDING_A_BOARD.md`). Then run
   `python3 scripts/enrich.py`: it reads the advert behind every promising
   posting and behind titles that say nothing ("PhD position"), fills in
   missing deadlines, flags languages, proposals, tests, MSCA funding, pay and
   contacts, and rescores. Say which adverts it could not read. Then
   `python3 scripts/ops.py new`: everything found since the last look, on-topic
   posts stopped by a gate, and what changed (moved deadlines, adverts that
   left their board). It shows each posting once; `postings` lists them all.
6. Triage the new ones by title, summary and signals only:
   - dismiss obvious misses: `python3 scripts/ops.py dismiss <id> <reason>`
   - skip anything already in `data/tracker.csv`
   - note gates visible at a glance (expired, wrong role, MSCA mobility rule,
     `gate-language-*`). A language gate is a pattern match: list those under
     "blocked" with their topic instead of dropping them silently.
7. Report a table of at most 15: prefilter, title, institution, country,
   deadline, days left, one line on why it might fit (the `why` line says which
   words matched, and in which language), flags. Nearest deadlines
   first among similar scores. Then name the 3-5 that deserve `evaluate` first.

Every few weeks, or when results feel thin or noisy: `python3 scripts/ops.py audit`
shows which keywords, queries and boards earn their place, and the near misses.
Propose edits to `config/search.json`; the candidate decides.

Do not evaluate in depth here and do not draft anything.
