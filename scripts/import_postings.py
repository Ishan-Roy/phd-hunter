#!/usr/bin/env python3
"""Import postings collected in the browser pane into data/postings.json.

    python3 scripts/import_postings.py data/inbox/academicpositions.txt

For job boards that block scripts (Academic Positions). The input is the text
returned by scripts/browser/academicpositions.js, one advert per line:

    url-or-path|title|institution|city|country|deadline(YYYY-MM-DD)|summary

A JSON file with a "postings" list of objects using the same field names also
works. Imported postings get the same prefilter score, region check and
duplicate check as scanned ones. Safe to run while a scan is still running.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import places  # noqa: E402
import scan  # noqa: E402
import store  # noqa: E402
from boards.base import posting  # noqa: E402
from dates import parse_date  # noqa: E402

BASES = {"academicpositions": "https://academicpositions.com/ad/"}


def read(path, source):
    raw = Path(path).read_text(encoding="utf-8").strip()
    if raw.startswith(("{", "[")):
        data = json.loads(raw)
        return data["postings"] if isinstance(data, dict) else data
    rows = []
    for line in raw.splitlines():
        parts = [p.strip() for p in line.strip().strip('"').split("|")]
        if len(parts) < 6 or not parts[0]:
            continue
        url = parts[0] if parts[0].startswith("http") else BASES.get(source, "") + parts[0]
        rows.append({"url": url, "title": parts[1], "org": parts[2], "city": parts[3],
                     "country": parts[4], "deadline": parts[5], "summary": "|".join(parts[6:])})
    return [r for r in rows if r["url"].startswith("http") and r["title"]]


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    source = sys.argv[2] if len(sys.argv) > 2 else "academicpositions"
    cfg = store.load_config()
    found = []
    for row in read(sys.argv[1], source):
        p = posting(source, row["url"], row.get("title", ""), org=row.get("org", ""), country=places.country(row.get("country", "")),
                    city=row.get("city", ""), deadline=parse_date(row.get("deadline", "")),
                    summary=row.get("summary", ""), field=row.get("field", ""))
        p["query"] = "browser"
        found.append(p)
    if not found:
        sys.exit("No adverts in that file. Expected lines like: path|title|institution|city|country|deadline|summary")
    with store.edit_postings() as postings:
        new, _, outside = scan.absorb(postings, found, cfg)
        scan.rescore(postings, cfg)
    print(f"{len(found)} read, {len(new)} new. Store holds {len(postings)} postings."
          + (f" {sum(outside.values())} outside Europe left out." if outside else "") + "\n")
    for p in sorted((postings[i] for i in new), key=lambda p: -p["prefilter"])[:25]:
        scan.show(p)


if __name__ == "__main__":
    main()
