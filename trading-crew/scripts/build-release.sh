#!/usr/bin/env bash
# Build a clean release zip of the Trading Desk Crew with no personal data.
# Usage: trading-crew/scripts/build-release.sh
# Output: dist/trading-desk-crew-<version>.zip  (dist/ is gitignored by default; check before committing)
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="$(cat "$HERE/VERSION" 2>/dev/null || echo 0.1.0)"
OUT="$HERE/../dist/trading-desk-crew-$VERSION"

rm -rf "$OUT" && mkdir -p "$OUT/agents" "$OUT/commands" "$OUT/profile" "$OUT/tools" "$OUT/tests" "$OUT/workspace/daily" "$OUT/workspace/setups" "$OUT/workspace/data"

cp "$HERE"/agents/*.md "$OUT/agents/"
cp "$HERE"/commands/*.md "$OUT/commands/"
cp "$HERE"/profile/trader-profile.template.md "$OUT/profile/"
cp "$HERE"/tools/*.py "$OUT/tools/"
cp "$HERE"/tests/*.py "$OUT/tests/"
cp "$HERE"/README.md "$HERE"/install.sh "$OUT/"
[ -f "$HERE/VERSION" ] && cp "$HERE/VERSION" "$OUT/"
head -1 "$HERE/workspace/journal.csv" > "$OUT/workspace/journal.csv"   # header only, never the rows
touch "$OUT/workspace/daily/.gitkeep" "$OUT/workspace/setups/.gitkeep" "$OUT/workspace/data/.gitkeep"

# Safety check: nothing personal or third-party may be in the release.
if grep -r -n -E "00000000|Vantage|learning/youtube|Source Channel" "$OUT" --include='*' -l >/dev/null 2>&1; then
  echo "Release check FAILED. These files still mention personal or third-party content:" >&2
  grep -r -l -E "00000000|Vantage|learning/youtube|Source Channel" "$OUT" >&2 || true
  echo "Fix those files, then run this again. Nothing was zipped." >&2
  exit 1
fi

# The release must pass its own tests when run from inside the package.
(cd "$OUT" && python3 -I -m unittest discover -s tests >/dev/null 2>&1) || { echo "Release tests FAILED inside the package. Nothing was zipped." >&2; exit 1; }

find "$OUT" -name __pycache__ -type d -prune -exec rm -rf {} +

(cd "$OUT/.." && rm -f "trading-desk-crew-$VERSION.zip" && zip -q -r "trading-desk-crew-$VERSION.zip" "trading-desk-crew-$VERSION")
echo "Built dist/trading-desk-crew-$VERSION.zip"
