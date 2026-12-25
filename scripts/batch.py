#!/usr/bin/env python3
"""Evaluate many positions at once with parallel headless agent workers.

    python3 scripts/batch.py --dry-run               # show what would run
    python3 scripts/batch.py --top 8 --workers 3     # best 8 unscored, 3 at a time
    python3 scripts/batch.py --ids euraxess-ab12cd34 jobsacuk-99887766 --deep
    python3 scripts/batch.py --cli codex             # another agent CLI

Each worker is a separate run of your agent CLI in non-interactive mode. It
gets one position, writes a report to reports/ and a small result file to
data/batch/<id>.json, and touches nothing else. When all workers are done this
script merges the scores into data/postings.json, so workers never write to
the same file.

Agent CLI: --cli takes a preset (claude, codex, gemini, opencode) or a full
command; the prompt is appended as the last argument. Set a default with
"batch": {"cli": "...", "workers": 3} in config/search.json. Headless runs
need permission to read files, run `python3 scripts/fetch.py` and write
reports: add your CLI's own flags for that to the command, e.g.
    --cli 'claude -p --permission-mode acceptEdits --allowedTools "Bash(python3 scripts/fetch.py:*)"'
Check your CLI's documentation for the exact flags.

Every worker costs tokens on your own account. Start with --top 3.
"""
import argparse
import concurrent.futures
import json
import shlex
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rubric  # noqa: E402
import store  # noqa: E402

ROOT = store.ROOT
OUT = ROOT / "data" / "batch"
PRESETS = {"claude": "claude -p", "codex": "codex exec", "gemini": "gemini -p", "opencode": "opencode run"}


def pick(postings, top, ids):
    if ids:
        chosen = [p for k, p in postings.items() if any(k == i or k.endswith(i) for i in ids)]
        missing = [i for i in ids if not any(k == i or k.endswith(i) for k in postings)]
        if missing:
            sys.exit(f"Not in the store: {', '.join(missing)}")
        return chosen
    pool = [p for p in postings.values()
            if p.get("status") in ("new", "seen") and not p.get("fit") and not store.gated(p)
            and not {"expired", "role-unclear", "not-phd-role", "outside-region", "left-board"} & set(p.get("flags", []))]
    pool.sort(key=lambda p: (-p.get("prefilter", 0), p.get("deadline") or "9999"))
    return pool[:top]


def build_prompt(p, deep):
    slug = "".join(c if c.isalnum() else "-" for c in (p.get("org", "") + "-" + p["title"]).lower())[:60].strip("-")
    ad = ROOT / "data" / "ads" / f"{p['id']}.txt"
    fields = {
        "id": p["id"], "title": p["title"], "org": p.get("org", ""), "country": p.get("country", ""), "url": p["url"],
        "ad_file": str(ad.relative_to(ROOT)) if ad.exists() else "none",
        "report": f"reports/batch-{slug}.md", "result": f"data/batch/{p['id']}.json",
        "depth": "full" if deep else "short",
        "depth_note": ("Research the supervisor and group as modes/evaluate.md step 4 describes."
                       if deep else "Read the supervisor's own profile page at most; score dimension 4 as 3 unless you read it."),
    }
    return (ROOT / "batch" / "worker-prompt.md").read_text().format(**fields), fields


def run_worker(p, cmd, deep, timeout):
    prompt, fields = build_prompt(p, deep)
    result = ROOT / fields["result"]
    if result.exists():
        result.unlink()
    log = OUT / f"{p['id']}.log"
    started = time.time()
    try:
        with log.open("w", encoding="utf-8") as fh:
            proc = subprocess.run(cmd + [prompt], cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT, timeout=timeout)
        state = "ok" if proc.returncode == 0 else f"exit {proc.returncode}"
    except subprocess.TimeoutExpired:
        state = "timeout"
    except FileNotFoundError:
        state = f"command not found: {cmd[0]}"
    return p["id"], state, round(time.time() - started), result


def merge(postings, outcomes):
    """Read the workers' result files into the postings. Returns [(fit, posting, result)]."""
    scored = []
    for pid, state, secs, result in outcomes:
        p = postings.get(pid)
        if not p:
            print(f"  FAILED {pid}: it is no longer in the store.")
            continue
        if not result.exists():
            log = OUT / f"{pid}.log"
            said = next((l.strip() for l in log.read_text(errors="ignore").splitlines() if l.strip()), "") if log.exists() else ""
            print(f"  FAILED {pid} ({state}, {secs}s): no result file." + (f' The CLI said: "{said[:120]}"' if said else "")
                  + f" Full log: data/batch/{pid}.log")
            if "log in" in said.lower() or "logged in" in said.lower() or "/login" in said:
                print("         Your agent CLI is not signed in in this terminal. Sign in there once, then rerun.")
            continue
        try:
            r = json.loads(result.read_text(encoding="utf-8"))
            gates, dims = [str(g) for g in r.get("gates_failed") or []], None
            if r.get("dims"):  # the total is worked out here, the same way for every worker
                dims = rubric.parse(" ".join(f"{k}={v}" for k, v in r["dims"].items()))
                fit = rubric.total(dims, gates)[0]
            else:
                fit = float(r["fit"])
                fit = min(fit, rubric.GATE_CAP) if gates else fit
            if r.get("id") != pid or not 1.0 <= fit <= 5.0:
                raise ValueError("wrong id or fit out of range")
        except (ValueError, KeyError, TypeError) as exc:
            print(f"  FAILED {pid}: result file is not usable ({exc}).")
            continue
        p["fit"], p["scored"] = round(fit, 1), store.today().isoformat()
        if p.get("status") != "tracked":
            p["status"] = "evaluated"
        if dims:
            p["dims"] = dims
        p["verdict"] = f"Blocked: {', '.join(gates)}"[:120] if gates else str(r.get("verdict") or rubric.band(fit))[:120]
        p["report"] = str(r.get("report", ""))[:200]
        p["batch"] = {"date": store.today().isoformat(), "checks": r.get("checks", []), "gates_failed": gates}
        scored.append((fit, p, r))
    return scored


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--top", type=int, default=5, help="how many of the best unscored positions (default 5)")
    ap.add_argument("--ids", nargs="*", help="specific posting ids instead of the top N")
    ap.add_argument("--workers", type=int, help="how many run at once (default 3)")
    ap.add_argument("--cli", help="preset name or full command; the prompt is appended")
    ap.add_argument("--deep", action="store_true", help="full evaluation with supervisor research (slower, costs more)")
    ap.add_argument("--timeout", type=int, default=900, help="seconds per worker")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    cfg = store.read_json(store.CONFIG, {}).get("batch", {})
    cli = a.cli or cfg.get("cli") or "claude"
    cmd = shlex.split(PRESETS.get(cli, cli))
    workers = max(1, min(a.workers or cfg.get("workers", 3), 8))
    chosen = pick(store.load_postings(), a.top, a.ids)
    if not chosen:
        sys.exit("Nothing to evaluate: no unscored, open, unblocked positions. Run scan and enrich first.")

    print(f"{len(chosen)} position(s), {workers} at a time, {'full' if a.deep else 'short-form'} evaluation, command: {' '.join(cmd)} <prompt>\n")
    for p in chosen:
        print(f"  {p.get('prefilter', 0):3d}  {p['id']:28s} {p['title'][:60]}")
    if a.dry_run:
        print("\nDry run: nothing started. First prompt:\n" + "-" * 60 + "\n" + build_prompt(chosen[0], a.deep)[0])
        return

    OUT.mkdir(parents=True, exist_ok=True)
    (ROOT / "reports").mkdir(exist_ok=True)
    print()
    outcomes = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(run_worker, p, cmd, a.deep, a.timeout) for p in chosen]
        for done in concurrent.futures.as_completed(futures):
            outcome = done.result()
            outcomes.append(outcome)
            print(f"  finished {outcome[0]} ({outcome[1]}, {outcome[2]}s)")
    print()
    with store.edit_postings() as postings:  # opened only now: a scan or a decision made meanwhile is kept
        scored = merge(postings, outcomes)
    for fit, p, r in sorted(scored, key=lambda x: -x[0]):
        print(f"{fit:.1f}  {p['title'][:66]}\n     {p.get('org', '')[:40]} | {p['verdict']}\n     + {r.get('reason_in', '')[:100]}\n     - {r.get('reason_out', '')[:100]}")
    print(f"\n{len(scored)} of {len(chosen)} scored. Short-form scores: run evaluate on the best before applying.")
    sys.exit(0 if len(scored) == len(chosen) else 1)


if __name__ == "__main__":
    main()
