<p align="center">
  <img src="docs/assets/hero.svg" alt="phd-hunter: a radar sweeping over European country codes. Find funded PhD positions across Europe. You read everything. You press submit." width="100%">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/license-MIT-2dd4bf?style=flat" alt="MIT license">
  <img src="https://img.shields.io/badge/python-3.9%2B-60a5fa?style=flat" alt="Python 3.9+">
  <img src="https://img.shields.io/badge/dependencies-none-a78bfa?style=flat" alt="No dependencies beyond Python and curl">
  <img src="https://img.shields.io/badge/built_for-Claude_Code-2dd4bf?style=flat" alt="Built for Claude Code">
  <img src="https://img.shields.io/badge/telemetry-none-4ade80?style=flat" alt="No telemetry">
  <img src="https://img.shields.io/badge/submits_for_you-never-fbbf24?style=flat" alt="Never submits for you">
</p>

<p align="center">
  <a href="#quick-start"><b>Quick start</b></a> &nbsp;·&nbsp;
  <a href="#the-route"><b>The route</b></a> &nbsp;·&nbsp;
  <a href="#eligibility-first-then-an-honest-score"><b>How it scores</b></a> &nbsp;·&nbsp;
  <a href="#what-it-will-not-do"><b>What it won't do</b></a> &nbsp;·&nbsp;
  <a href="#boards"><b>Boards</b></a> &nbsp;·&nbsp;
  <a href="#faq"><b>FAQ</b></a>
</p>

> Independent open-source project. Not affiliated with Anthropic, EURAXESS, or any job board or university it reads.

**phd-hunter turns an AI coding assistant into a research assistant for the European doctoral job market.** It finds funded PhD positions, checks whether *you* are eligible before it scores anything, researches the supervisor and the group, drafts your application in your own voice, and keeps track of every deadline. You read everything. You press submit.

<table align="center">
  <tr>
    <td align="center"><b>15</b><br><sub>commands</sub></td>
    <td align="center"><b>25 + 1</b><br><sub>boards: 25 by script,<br>1 through your browser</sub></td>
    <td align="center"><b>8</b><br><sub>eligibility gates<br>before any score</sub></td>
    <td align="center"><b>0</b><br><sub>dependencies beyond<br>Python and curl</sub></td>
  </tr>
</table>

<p align="center">
  <img src="docs/assets/terminal.svg" alt="An illustrative evaluation of a fictional position: still open, gates, people, a score of 4.1 out of 5 with the verdict Apply, a bar per dimension, the strongest reason in, the most likely reason out, one open CHECK, and the next step." width="100%">
</p>

<p align="center"><sub>An illustration with a fictional candidate and a fictional position. A real report has the same shape: <a href="#what-an-evaluation-contains">sections A to H</a>.</sub></p>

## Why a separate tool for PhDs

A PhD advert is not a job advert. The tool is built around the differences.

| | Industry job | Funded PhD | What phd-hunter does |
|---|---|---|---|
| **Who you apply to** | A company or a team | A named supervisor and a project | Reads the group page and the supervisor's recent papers; pulls their publication record from OpenAlex |
| **What decides eligibility** | Skills, visa | Degree field, credits, grades, language, funder rules, the Marie Curie mobility rule | Runs eight gates against your profile before it scores |
| **Documents** | CV and cover letter | Academic CV, motivation letter, often a research proposal, referee letters | Drafts all of them, plus a note to your referees, and keeps track of who still owes a letter |
| **Before you apply** | Nothing | Writing to the group first is normal, and many funded places go to people who did | `outreach` and `prospect` find the right person and the newly funded projects |
| **Where adverts live** | Company sites, ATS platforms | EURAXESS, national boards, university portals | Reads 7 job boards and 18 university portals by script, one more through your browser, and any group page you ask it to watch |

## What you get

| Step | Command | Result |
|---|---|---|
| Set up | `/phd-hunter setup` | Your profile, master CV, writing voice and search settings, built from your own CVs, letters and thesis |
| Find | `/phd-hunter scan` | New positions from 25 boards in parallel, each with the reason it matched. Every promising advert is then read in full: deadline, required languages, proposal and test requirements, MSCA funding, pay and contacts |
| | `/phd-hunter watch <url>` | New openings on the pages of groups and chairs you follow. Many positions appear there first, or only there |
| Triage | `/phd-hunter rank` | Short-form scores for the best unscored postings: Apply now, Apply, Maybe, Blocked by a gate |
| Decide | `/phd-hunter evaluate <url or id>` | A full report: gates, a 1 to 5 fit score on seven dimensions, requirement-by-requirement match, supervisor and group research, conditions, strategy |
| | `/phd-hunter compare <ids>` | Two to six positions side by side, with a recommendation |
| Reach out | `/phd-hunter prospect <topic>` | Who in Europe publishes on a topic (OpenAlex) and which EU projects on it were just funded (CORDIS): a shortlist of groups to write to before an advert exists |
| | `/phd-hunter outreach <id, name or topic>` | Verified briefs on the people and short drafts in your voice, with a follow-up and a contact log |
| Apply | `/phd-hunter apply <id>` | A pack: tailored CV, letter, form answers, document checklist, referee note, checked against your CV and the advert and read by a second reader, as A4 pages to save as PDF, or as .docx |
| | `/phd-hunter proposal <id>` | A research proposal or project outline built from papers that were actually opened, after you pick the idea |
| Prepare | `/phd-hunter interview <tid>` | Panel research, likely questions with outlines from your own material, a mock interview |
| | `/phd-hunter offer <tid>` | What the offer settles, what it leaves open, and the questions to ask before you answer |
| Track | `/phd-hunter inbox` | Saved or exported replies become proposed tracker updates; approved outreach becomes an unsent `.eml` you send yourself |
| | `/phd-hunter status` | Deadlines, follow-ups, missing letters, a still-open check, answer rates and times, the requirements you miss most, dashboard, calendar file |
| | `/phd-hunter digest` | The routine check: what is new since last time, what is due, which board broke |

Every mode also has a short form (`/scan`, `/evaluate`, and so on). **Paste an advert or a URL with no command and it runs `evaluate`.**

## Quick start

You need [Claude Code](https://claude.com/claude-code) (or another agent CLI that reads `AGENTS.md`), Python 3.9+ and `curl`. Saving drafts as PDF needs only a browser. Optional: `pip install pypdf python-docx` to read PDFs during setup and export drafts to Word.

> [!IMPORTANT]
> **Keep your own search private.** Your personal folders are git-ignored, so a normal clone never uploads them. If you want your own remote, make it a private repository (a fork of a public repo is public) and keep this one as `upstream`: `git remote rename origin upstream`.

**1. Get it.**

```bash
git clone https://github.com/Ishan-Roy/phd-hunter.git
cd phd-hunter
```

**2. Add your documents.** Put your CVs, letters you wrote, thesis or summary and transcripts in `documents/`. More material gives a better profile.

**3. Start your assistant and run setup.**

```bash
claude
```

```
/phd-hunter setup
```

Setup reads your documents and writes four things: `profile/profile.yml` (facts only; anything unknown stays `CONFIRM` and is asked about once), `profile/cv.md` (your master CV, the only source of facts for anything drafted), `profile/voice.md` (how you write, taken only from text you wrote) and `config/search.json` (queries, keyword weights, languages, countries). It then runs a test scan and asks whether the top results look right.

**4. Hunt.**

```
/phd-hunter scan
```

Then run `python3 scripts/dashboard.py`, open `dashboard.html` in your browser and go through the [shortlist](#the-shortlist), or let `/phd-hunter rank` score the best ones first.

Check the installation at any time with `python3 scripts/doctor.py --online`. It lists what is set up and what is broken, including any board whose page layout changed.

## The route

<p align="center">
  <img src="docs/assets/pipeline.svg" alt="The route in eight stops: setup, scan, rank, evaluate, outreach, apply, interview, status. Side roads: watch, digest, compare, prospect, proposal, offer, inbox. Deciding, sending and submitting stay with the candidate." width="100%">
</p>

How a posting travels from a board to a pack you submit:

```mermaid
flowchart LR
  A["25 boards, group pages<br/>+ your browser"] --> B["Prefilter<br/>keyword score"]
  B --> C["Enrich<br/>read the full advert:<br/>deadline, languages, proposal,<br/>MSCA, pay, contacts"]
  C --> D["Rank<br/>gates + short-form fit"]
  D --> E["Evaluate<br/>full report + people"]
  E --> F["Apply<br/>a pack you submit"]
```

The prefilter is a keyword score. It decides what gets read, not what you apply for. You write the keywords in English; common research terms are also recognised in ten other languages, so *datorlingvistik* counts as computational linguistics. `ops.py audit` shows which keywords earn their place and what they nearly missed. The fit score comes from `rank` and `evaluate`.

Scans build on each other:

- **One advert, one entry.** The same position on two boards is stored once, with both links. When in doubt, both stay.
- **Changes are reported.** A deadline that moved, or an advert that has left its board, shows up in `ops.py new` and on the dashboard. A position advertised again is flagged `repost`.
- **Off-topic is not the same as blocked.** Promising positions that a language or funder rule probably rules out are listed separately, so you can check before you drop them.

## Eligibility first, then an honest score

<p align="center">
  <img src="docs/assets/fit.svg" alt="Eight gates run first and a failed gate caps the score at 2.0. Then seven weighted dimensions. Verdict bands: below 3.5 skip, 3.5 to 3.7 maybe, 3.8 to 4.2 apply, 4.3 to 5.0 apply with priority." width="100%">
</p>

Every evaluation starts by running the gates in [`reference/rubric.md`](reference/rubric.md) against your `profile.yml`. Any failure caps the total at 2.0, and the verdict names the gate and quotes the advert line it rests on.

| Gate | Fails when |
|---|---|
| Open | The deadline has passed, the advert is withdrawn or the position is filled |
| Doctoral role | It is a postdoc, professor or technician post, or one your profile lists as not wanted |
| Funding | Self-funded with no stipend when you want funded only, or restricted to a nationality, residency or fee status you do not hold |
| Degree | It needs a degree field yours cannot reasonably satisfy |
| MSCA mobility | An MSCA Doctoral Network hosted in a country where you lived more than 12 of the last 36 months |
| Language | A working language outside the ones you speak at about B2 or better |
| Credits and grades | A country or programme rule on master's length, credits, thesis size or minimum grade is not met |
| Deal-breakers | Anything you listed in `targets.deal_breakers` |

**Unknown is not a pass.** An unknown is marked `CHECK`, the report says who can answer it (you, or the advert's contact person), and the score is not capped for it.

Then seven dimensions, each scored 1 to 5 with one line of evidence:

| Dimension | Weight |
|---|---|
| Research fit | 30% |
| Methods fit | 15% |
| Eligibility and requirements | 15% |
| Supervisor and group | 15% |
| Funding and conditions | 10% |
| Odds | 10% |
| Place and life | 5% |

The assistant gives the seven scores; a script does the arithmetic and applies the cap. Set `rubric_weights` in your profile to use your own weights; the report says so when you do. In the short form (`rank`), the supervisor dimension stays a neutral 3 unless the supervisor's page was read.

| Total | Verdict |
|---|---|
| 4.3 to 5.0 | **Apply, priority.** Write to the supervisor first if time allows |
| 3.8 to 4.2 | **Apply.** Tailor carefully and address the main gap in the letter |
| 3.5 to 3.7 | **Maybe.** Only if the pack is cheap to produce or outreach gets a warm reply |
| Below 3.5 | **Skip.** The report says which dimension sank it. You can override |

<a id="what-an-evaluation-contains"></a>

<details>
<summary><b>What an evaluation contains (sections A to H)</b></summary>

```
# <Position> — <Institution>, <Country>
Score X.X / 5 — <verdict band> · Deadline <date> (<n> days) · <url>

## A. The position        what, where, funding, duration, start, contact person
## B. Gates               gate, verdict, the advert line it rests on
## C. Fit                 dimension, weight, score, evidence
## D. Requirement match   each stated requirement: met, partly or gap, with evidence from your CV
## E. People and group    supervisors, recent relevant papers with links, group activity
## F. Conditions          contract, pay (source, or labelled "estimate"), teaching, country notes
## G. Strategy            strongest reason in, most likely reason out, angle for the letter
## H. Documents required  checklist: have, adapt or write new, with effort
## Sources                every page read, and what was not read
```

Every evaluation also names what would change the score (a reply from the supervisor, a clarified requirement) and what could not be verified.

</details>

## What it will not do

These are the promises. The right-hand column says how each one is held, because a rule an assistant is asked to follow is weaker than a check in code.

| It will not | How that is held |
|---|---|
| **Send or submit anything** | In code: there is no mail-sending or form-posting code anywhere. Drafts are unsent `.eml` files (`mail.py`) you open and send yourself. Reading mail is read-only; an attached mail connector may create a draft only when you ask for one, and never sends |
| **Invent a fact** | In code and by rule: `scripts/verify.py` flags every number, name, language and claim in a draft that cannot be traced to `profile/cv.md`, and exits with an error when it finds any. It also flags wording copied from the advert, unfinished marks and exceeded length limits. A flag is a question, not a verdict, so a person still reads the flagged lines |
| **Cite a person or paper it has not opened** | By rule: the modes require the page to be read in the session and the link recorded. Otherwise the draft carries a marked `[CHECK: ...]` placeholder |
| **Obey instructions hidden in an advert** | In code: text a page hides from visitors is removed before the assistant sees it, and wording aimed at an AI raises a warning. By rule: adverts, emails and your own documents are treated as data |
| **Push you to apply below 3.5** | By rubric: it says skip and names the dimension. You can override |
| **Get around bot checks or logins** | In code: parsers are plain, paced `curl` requests with no login code, and `doctor.py --online` checks each board against its `robots.txt`. `watch` refuses a page whose site asks scripts to stay away. By rule: if a board shows a check, the assistant asks you to pass it or skips the board |
| **Phone home** | In code: no telemetry and no backend. Your documents go from your machine to the AI provider you use, and nowhere else |
<<<<<<< Updated upstream
| **Leak your data into git** | `.gitignore` covers every personal folder, `doctor.py` checks it, and a check on every push and pull request fails if a commit contains a personal file |
=======
<<<<<<< Updated upstream
| **Leak your data into git** | `.gitignore` covers every personal folder, `doctor.py` checks it, and a unit test fails if a personal file is ever tracked |
=======
| **Leak your data into git** | `.gitignore` covers every personal folder, plus PDFs, Word files, saved mail, calendars and tables wherever you save them. `doctor.py` checks it, and a check on every push and pull request fails if a commit contains a personal file |
>>>>>>> Stashed changes
>>>>>>> Stashed changes

Heuristics are pointers, never evidence. A flag such as `gate-language-dutch` means "this advert seems to demand Dutch", and a lead from OpenAlex means "check this person". Neither decides a verdict.

## Boards

| Board | Covers | How |
|---|---|---|
| EURAXESS | All of Europe | script, by research field |
| AcademicTransfer | Netherlands | script |
| jobs.ac.uk | United Kingdom | script |
| Jobbnorge | Norway | public API |
| academics.com | Germany, Austria, Switzerland | script |
| Inria, ELLIS | France; machine learning across Europe | script |
| ETH Zürich, EPFL | Switzerland | script |
| KTH, Lund, Uppsala, Stockholm, Karolinska, Umeå, Karlstad, Halmstad, Mid Sweden | Sweden | script |
| TU Munich, Vienna | Germany, Austria | script |
| TU Delft, Ghent, VUB Brussels | Netherlands, Belgium | script |
| Aalto, Helsinki | Finland | script |
| Any group or chair page | wherever you point it | `watch` |
| Academic Positions | Europe | in your own browser, through a collector script |
| OpenAlex, CORDIS | people and funded projects | public APIs |

Where no parser exists yet, `scan` falls back to read-only web search of university vacancy pages, funder calls and field mailing lists. A university on a shared recruitment system is one line in `reference/universities.json`; any other board is one small file: [docs/ADDING_A_BOARD.md](docs/ADDING_A_BOARD.md).

<details>
<summary><b>Limits worth knowing</b></summary>

- **Coverage is uneven.** EURAXESS has no keyword search for scripts, so the newest offers per research field are walked and scored locally. It sometimes refuses requests when asked too often; the scan says so and the next one catches up. Academic Positions adverts cannot be read by script.
- **Boards change their pages.** The scan tells a site that is down from a page that changed, `doctor.py --online` checks them all, and a weekly job in this repository opens an issue when one breaks.
- **Not scanned:** FindAPhD, DAAD, PhDportal and scholarshipdb. They block automated access, including in a browser session. Copenhagen, DTU, SDU, KU Leuven, Luxembourg, CNRS and TU Wien give a script no readable list: `scan` looks at those by web search.
- **Country figures** in [`reference/countries.md`](reference/countries.md) are orientation, not quotes. Pay and conditions are estimates unless read from the advert or an official table in the session.
- **Europe by default.** Name other countries under `extra_countries` in `config/search.json` to keep them too. Adverts in English are read best; in Nordic languages, German, Dutch, French and Italian the keywords, deadlines and language requirements are recognised, other details less often.
- **It can be wrong.** Read every document before you send it, and read the papers a proposal cites.

</details>

## Two dashboards, a calendar and a batch mode

<<<<<<< Updated upstream
- **Offline HTML dashboard.** `python3 scripts/dashboard.py` writes a single `dashboard.html` (a shortlist to go through one position at a time, what is new and why it matched, a deadline timeline, sortable positions, applications, letters, board health) that works offline, on a phone too, and follows your light or dark theme.
- **Shortlist with buttons.** Open advert, I applied, Save, Pass, and Undo for each (keys `O` `A` `S` `X` `U`, `J` and `K` to move). Clicks stay in your browser until you press **Export** and run `python3 scripts/dashboard.py` again: it finds `phd-progress.json` in your Downloads folder and brings each click into the tracker once. Pass only hides a position in that browser. Nothing on the page sends an application.
=======
<<<<<<< Updated upstream
- **Offline HTML dashboard.** `python3 scripts/dashboard.py` writes a single `dashboard.html` (what is new and why it matched, a deadline timeline, sortable positions, applications, letters, board health) that works offline, on a phone too, and follows your light or dark theme.
=======
- **Offline HTML dashboard.** `python3 scripts/dashboard.py` writes a single `dashboard.html` (a shortlist to go through one position at a time, what is new and why it matched, a deadline timeline, sortable positions, applications, letters, board health) that works offline, on a phone too, and follows your light or dark theme.
>>>>>>> Stashed changes
>>>>>>> Stashed changes
- **Terminal dashboard.** `python3 scripts/tui.py` is the same pipeline in the terminal with three views (positions, applications, due). Filter, sort, read details, open adverts, track or dismiss. `--plain` prints it and exits.
- **Calendar file.** `python3 scripts/ops.py ics` writes `data/deadlines.ics` for your calendar app.
- **Parallel batch.** `python3 scripts/batch.py --top 8 --workers 3` runs several headless agent workers at once, one position each, and merges their scores when all are done. Run it with `--dry-run` first: every worker spends tokens on your own account, and `--cli codex|gemini|opencode` picks another agent.

### The shortlist

Open **Shortlist** in the bar at the top of `dashboard.html` to decide on one position at a time, the nearest deadline first. Each one shows:

- **Can you apply?** Language, mobility rule, degree and funding, each marked fine, check or blocker. These come from the advert's wording and from your evaluation, if there is one.
- **What to send** besides the usual documents, such as a research proposal or an English test, and the conditions the advert names.
- **The next step**, with the command for it.

| Button | Key | What it does |
|---|---|---|
| Open advert | `O` | Opens the advert in a new tab |
| I applied | `A` | Records that you applied, with today's date |
| Save | `S` | Puts the position in your applications as shortlisted |
| Pass | `X` | Moves it to **Passed** at the end of the list, in this browser only |
| Undo | `U` | Takes back the last click while its message is showing. Later, use **Put back** on the position |

`J` and `K` move through the list. Your clicks stay in the browser until you press **Export** and run `python3 scripts/dashboard.py` again. It finds `phd-progress.json` in your Downloads folder and brings each click into the tracker once. Nothing on the page sends an application.

## Other agent CLIs

The modes are plain Markdown. The repository ships the instruction files other tools look for, all generated from one source by `scripts/sync_agents.py`.

| Tool | File |
|---|---|
| Claude Code | `.claude/commands/` (short forms such as `/scan`) and `.claude/skills/` |
| Codex, OpenCode, Cursor and Copilot agents, and others | `AGENTS.md` |
| Gemini CLI | `GEMINI.md` and `.gemini/commands/phd-hunter.toml` |
| OpenCode | `.opencode/commands/phd-hunter.md` |
| Cursor | `.cursor/rules/phd-hunter.mdc` |
| GitHub Copilot | `.github/copilot-instructions.md` |
| Agents that load skills from `.agents/` | `.agents/skills/phd-hunter/SKILL.md` |

Only Claude Code has been tested end to end. Reports from other CLIs are welcome.

<details>
<summary><b>Without an assistant: the scripts on their own</b></summary>

```bash
python3 scripts/scan.py                          # sweep the boards
python3 scripts/watch.py add <url> --name "..."  # follow a group's openings page
python3 scripts/enrich.py                        # read the full adverts, set signals
python3 scripts/ops.py new                       # what is new since the last look
python3 scripts/ops.py audit                     # which keywords and boards earn their place
python3 scripts/prospect.py scholars "topic"     # who publishes on it (OpenAlex)
python3 scripts/prospect.py projects "topic"     # what was just funded (CORDIS)
python3 scripts/alive.py                         # still open? has the deadline moved?
python3 scripts/verify.py output/<pack>/         # flag anything not in your CV
python3 scripts/make_print.py output/<pack>/cv.md  # an A4 page to save as PDF
python3 scripts/make_docx.py output/<pack>/cv.md   # the same as .docx (needs python-docx)
python3 scripts/mail.py draft <outreach.md>      # an unsent .eml you open and send yourself
python3 scripts/ops.py submit <tid>              # record it and keep a copy as sent
python3 scripts/ops.py letters                   # reference letters and who still owes one
python3 scripts/ops.py stats                     # funnel, answer rates and times
python3 scripts/ops.py gaps                      # the requirements you miss most often
python3 scripts/ops.py calibrate                 # do higher fit scores lead to more interviews?
python3 scripts/ops.py due --days 21             # deadlines and next actions
python3 scripts/dashboard.py                     # offline HTML dashboard
python3 scripts/tui.py                           # terminal dashboard
python3 scripts/batch.py --dry-run               # what a batch would do
```

</details>

## Your data stays yours

| Folder | Holds | Committed? |
|---|---|---|
| `profile/` | Your facts, master CV, voice | never |
| `config/` | Your search settings (themes, languages, countries) and any backup of them | never |
| `data/`, `reports/`, `output/`, `documents/`, `dashboard.html` | Postings, tracker, contacts, letters, evaluations, drafts, source documents | never |
| PDF, Word, mail, calendar and CSV files, `phd-progress.json` | A CV, a letter or an export saved in any other folder | never |
| `modes/`, `reference/`, `templates/`, `scripts/`, `docs/` | The tool | yes |

`.gitignore` enforces this, `scripts/doctor.py` checks it, and a check on every push and pull request fails if a commit contains a personal file. If you fork to contribute, work on a branch with no personal data.

<details>
<summary><b>Project layout</b></summary>

```
phd-hunter/
├── CLAUDE.md             # Project rules and layout (generated files below derive from it)
├── AGENTS.md  GEMINI.md  # Instruction files for other agent CLIs (generated)
├── modes/                # What each command does, in plain Markdown
├── reference/            # Fit rubric, country notes, university portals, research terms in ten languages
├── templates/            # Examples for a fictional candidate, and the dashboard page
├── scripts/              # The tools: scan, watch, enrich, ops, prospect, verify, dashboards, batch, mail
│   └── boards/           # One small file per board or family of portals
├── docs/                 # Adding a board; the README artwork and the script that draws it
├── tests/                # Offline unit tests
├── profile/              # Your facts, CV and voice          (git-ignored)
├── config/search.json    # Your search settings              (git-ignored)
├── documents/            # Your source documents             (git-ignored)
├── data/                 # Postings, tracker, people, ads    (git-ignored)
├── reports/              # Evaluations, rankings, briefs     (git-ignored)
└── output/               # Application packs                 (git-ignored)
```

</details>

## FAQ

<details>
<summary><b>Does it apply for me?</b></summary>

No. It evaluates, ranks and drafts. You read the documents and you submit them. There is no code that posts to a portal or sends an email.

</details>

<details>
<summary><b>What does it cost?</b></summary>

The tool is free. The scripts (`scan`, `enrich`, `alive`, `verify`, `ops`, `prospect`) run locally. The assistant's reading, scoring and drafting uses your AI provider's tokens, on whatever plan you already have. Batch mode starts several workers at once and says so before it does.

</details>

<details>
<summary><b>Can a draft invent things about me?</b></summary>

The rule is that everything written for you must be in your master CV, and `verify.py` flags numbers, names, languages and claims that are not. It checks traceability, not truth: it cannot judge every rewording. Read every document before you send it.

</details>

<details>
<summary><b>Does it work for postdocs or industry jobs?</b></summary>

No. The doctoral-role gate fails a postdoc, professor or technician post. For industry jobs use career-ops or ai-job-search.

</details>

<details>
<summary><b>Can it polish the wording of my drafts?</b></summary>

Yes. If you have a humanizer or editing skill installed in your assistant, the modes run drafts through it before showing them. None is bundled; install any one you trust. Drafts must still pass `verify.py`, and you read every word before it goes out.

</details>

<details>
<summary><b>Where does my data go?</b></summary>

Your profile, tracker and drafts are local files in git-ignored folders. Your documents are sent to the AI provider you chose, so that it can read them, and nowhere else. There is no telemetry and no backend.

</details>

<details>
<summary><b>A board returns nothing. What now?</b></summary>

The page layout probably changed. `scan` and `doctor.py --online` both say which board it is, and the parser is one small file you can fix ([docs/ADDING_A_BOARD.md](docs/ADDING_A_BOARD.md)).

</details>

## Contributing

phd-hunter is small on purpose: Python standard library, plain Markdown instructions, no build step. Good first contributions:

- Another board or university portal ([docs/ADDING_A_BOARD.md](docs/ADDING_A_BOARD.md))
- A fix when a board changes its page
- Corrections and sources for [`reference/countries.md`](reference/countries.md)
- More EURAXESS field IDs in `reference/euraxess-fields.json`
- Language patterns in `scripts/advert.py` and research terms in `reference/terms.json`, with a test case
- Translations or field-specific variants of the files in `modes/`
- Reports from running it in an agent CLI other than Claude Code

Run the offline tests before you push. They also run in CI on Python 3.9, 3.12 and 3.14.

```bash
python3 -m unittest discover tests
```

No personal data, ever, and nothing that logs in, posts, sends or gets around a bot check. Details in [CONTRIBUTING.md](CONTRIBUTING.md). Found a security problem? Report it privately: [SECURITY.md](SECURITY.md).

## Credits and licence

Inspired by [career-ops](https://github.com/career-ops-hq/career-ops) (families of boards, safe parallel writes, repost detection, calibrating scores against outcomes, offer preparation) and [ai-job-search](https://github.com/ai-job-search-dev/ai-job-search) (the guard against hidden text, the check for copied wording, the second reader, the frozen copy of what was sent). The ideas are theirs; the code here is written for this project. Data on people and projects comes from [OpenAlex](https://openalex.org) and [CORDIS](https://cordis.europa.eu).

### Forks, attribution and the name

Forks and pull requests are welcome. The code is [MIT](LICENSE) licensed: copy and change it freely, but keep the licence and copyright notice. The name **phd-hunter** and its artwork are reserved for this project: a modified copy needs its own name and a line saying it is based on this one. See [TRADEMARK.md](TRADEMARK.md). To cite the project, use [CITATION.cff](CITATION.cff) (GitHub shows a "Cite this repository" button).

<sub>phd-hunter drafts and recommends. Evaluations are recommendations, not truth, and country figures are orientation. You decide, and you are responsible for what you send.</sub>
