#!/usr/bin/env bash
# Fails when a commit after $BASE adds or changes a file that .gitignore covers.
# Used by workflows/no-user-data.yml; .gitignore is the only list of what is personal.
set -euo pipefail

if git cat-file -e "${BASE:-none}^{commit}" 2>/dev/null; then
  range="$BASE..HEAD"
elif [ "${ON_MAIN:-false}" != true ] && git cat-file -e "${MAIN:-none}^{commit}" 2>/dev/null; then
  range="$MAIN..HEAD"  # a new branch, or one that was force-pushed
else
  range=HEAD
fi

changed=$(mktemp)
found=$(mktemp)
trap 'rm -f "$changed" "$found"' EXIT
git log -m -z --format= --name-only --diff-filter=ACMRT "$range" > "$changed"
# Letter case is ignored, so CV.PDF counts too. Exit code 1 means nothing matched.
git -c core.ignorecase=true check-ignore --no-index --stdin -z < "$changed" > "$found" || [ $? -eq 1 ]

if [ -s "$found" ]; then
  sort -zu "$found" | while IFS= read -r -d '' f; do
    echo "::error::Personal data does not belong in this repository: $(printf '%q' "$f"). Take it out of the commits, not only out of the last one."
  done
  exit 1
fi
echo "No personal files in $range."
