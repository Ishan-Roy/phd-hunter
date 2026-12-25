"""The arithmetic of reference/rubric.md, so a total is computed and never guessed. Not a command: import it."""
import re

import store

# key, name in the rubric, default weight in percent
DIMS = [("research", "Research fit", 30), ("methods", "Methods fit", 15), ("eligibility", "Eligibility and requirements", 15),
        ("supervisor", "Supervisor and group", 15), ("funding", "Funding and conditions", 10), ("odds", "Odds", 10), ("place", "Place and life", 5)]
GATE_CAP = 2.0
BANDS = [(4.3, "Apply, priority"), (3.8, "Apply"), (3.5, "Maybe"), (0, "Skip")]


def weights():
    """The weights from `rubric_weights` in profile/profile.yml when it has all seven, else the defaults.
    Returns ({key: percent}, True when they are the candidate's own)."""
    default = {k: w for k, _, w in DIMS}
    path = store.PROFILE / "profile.yml"
    if not path.exists():
        return default, False
    block = re.search(r"^rubric_weights:[ \t]*(\{[^}]*\}|(?:[ \t]*(?:#.*)?\n(?:[ \t]+.*\n?)*))", path.read_text(encoding="utf-8"), re.M)
    found = {}
    for key, value in re.findall(r"([A-Za-z_]+)[\w &-]*:\s*(\d+(?:\.\d+)?)", re.sub(r"#.*", "", block.group(1)) if block else ""):
        dim = next((k for k in default if key.lower().startswith(k)), None)
        if dim:
            found[dim] = float(value)
    if not found:
        return default, False
    if len(found) < len(default) or abs(sum(found.values()) - 100) > 0.5:
        raise SystemExit("rubric_weights in profile/profile.yml must name all seven dimensions "
                         f"({', '.join(default)}) and add up to 100. Found: {found}")
    return found, True


def parse(text):
    """"4,3,5,3,4,3,4" in rubric order, or "research=4 methods=3 ..." -> {key: score}."""
    parts = [p for p in re.split(r"[,\s]+", text.strip()) if p]
    keys = [k for k, _, _ in DIMS]
    if all("=" in p for p in parts):
        scores = {next((k for k in keys if name.lower().startswith(k[:4])), name): float(v) for name, v in (p.split("=") for p in parts)}
    else:
        scores = dict(zip(keys, map(float, parts))) if len(parts) == len(keys) else {}
    if set(scores) != set(keys) or not all(1 <= v <= 5 for v in scores.values()):
        raise ValueError(f"Give seven scores from 1 to 5, in this order: {', '.join(keys)}")
    return scores


def total(scores, gates=()):
    """(weighted total, own weights used?). A failed gate caps it at 2.0."""
    w, own = weights()
    value = sum(scores[k] * w[k] for k in w) / 100
    return round(min(value, GATE_CAP) if gates else value, 1), own


def band(fit):
    return next(name for floor, name in BANDS if round(fit, 1) >= floor)
