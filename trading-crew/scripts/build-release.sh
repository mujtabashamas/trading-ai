#!/usr/bin/env bash
# Build a clean release zip of the Trading Desk Crew with no personal data.
# Usage: trading-crew/scripts/build-release.sh
# Output: dist/trading-desk-crew-<version>.zip  (dist/ is gitignored by default; check before committing)
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VERSION="$(cat "$HERE/VERSION" 2>/dev/null || echo 0.1.0)"
OUT="$HERE/../dist/trading-desk-crew-$VERSION"

rm -rf "$OUT"
C="$OUT/trading-crew"   # agents refer to paths under trading-crew/, so the release keeps that folder
mkdir -p "$C/agents" "$C/commands" "$C/profile" "$C/tools" "$C/tests" "$C/guides/agents" "$C/evidence" "$C/workspace/daily" "$C/workspace/setups" "$C/workspace/data"

cp "$HERE"/agents/*.md "$C/agents/"
cp "$HERE"/commands/*.md "$C/commands/"
cp "$HERE"/profile/trader-profile.template.md "$HERE"/profile/sample-profile.md "$C/profile/"
cp "$HERE"/tools/*.py "$C/tools/"
cp "$HERE"/tests/*.py "$C/tests/"
cp "$HERE"/guides/*.md "$C/guides/"
cp "$HERE"/guides/agents/*.md "$C/guides/agents/"
cp "$HERE"/evidence/*.md "$C/evidence/"
cp "$HERE"/CHANGELOG.md "$HERE"/LICENSE-TERMS.md "$HERE"/DISCLAIMER.md "$C/"
cp "$HERE"/RELEASE-README.md "$C/README.md"
cp "$HERE"/RELEASE-README.md "$OUT/README.md"
cp "$HERE"/install.sh "$OUT/install.sh"

# Bundle the tool server, so the release is one self-contained zip (no GitHub download, no git needed).
MCP_SRC="${MCP_SRC:-$HERE/../../trading-crew-mcp}"
[ -f "$MCP_SRC/src/server.js" ] || { echo "Cannot find the tool server source at $MCP_SRC (set MCP_SRC)" >&2; exit 1; }
if [ -n "$(git -C "$MCP_SRC" status --porcelain 2>/dev/null)" ]; then echo "The tool server repo has uncommitted changes; commit them before building a release." >&2; exit 1; fi
mkdir -p "$OUT/trading-crew-mcp"
rsync -a --exclude node_modules --exclude .git --exclude 'screenshots' "$MCP_SRC"/ "$OUT/trading-crew-mcp/"
git -C "$MCP_SRC" rev-parse HEAD > "$OUT/trading-crew-mcp/BUNDLED_FROM_COMMIT"
for f in $(find "$OUT/trading-crew-mcp/src" -name '*.js'); do node --check "$f" || { echo "Syntax error in bundled $f" >&2; exit 1; }; done
[ -f "$HERE/VERSION" ] && cp "$HERE/VERSION" "$C/"
head -1 "$HERE/workspace/journal.csv" > "$C/workspace/journal.csv"   # header only, never the rows
cp "$HERE"/workspace/sample-journal.csv "$C/workspace/"
printf 'logged_utc,alert_id,created_utc,kind,level,direction,setup,status_when_logged,last_fired_utc,note\n' > "$C/workspace/alerts-log.csv"   # header only
touch "$C/workspace/daily/.gitkeep" "$C/workspace/setups/.gitkeep" "$C/workspace/data/.gitkeep"

# Safety check: nothing personal or third-party may be in the release.
if grep -r -n -E "00000000|Vantage|learning/youtube|Source Channel" "$OUT" --include='*' -l >/dev/null 2>&1; then
  echo "Release check FAILED. These files still mention personal or third-party content:" >&2
  grep -r -l -E "00000000|Vantage|learning/youtube|Source Channel" "$OUT" >&2 || true
  echo "Fix those files, then run this again. Nothing was zipped." >&2
  exit 1
fi

# Unfinished placeholders must not ship.
if [ -z "${ALLOW_PLACEHOLDERS:-}" ] && grep -r -l -E "<!--EXAMPLE-->|placeholder, filled in|DRAFT: have a lawyer review|to be decided by the seller" "$OUT" >/dev/null 2>&1; then
  echo "Release check FAILED: unfinished placeholders in:" >&2; grep -r -l -E "<!--EXAMPLE-->|placeholder, filled in|DRAFT: have a lawyer review|to be decided by the seller" "$OUT" >&2; exit 1
fi

# The release must pass its own tests when run from inside the package.
(cd "$C" && python3 -I -m unittest discover -s tests >/dev/null 2>&1) || { echo "Release tests FAILED inside the package. Nothing was zipped." >&2; exit 1; }

find "$OUT" -name __pycache__ -type d -prune -exec rm -rf {} +

(cd "$OUT/.." && rm -f "trading-desk-crew-$VERSION.zip" && zip -q -r "trading-desk-crew-$VERSION.zip" "trading-desk-crew-$VERSION")
echo "Built dist/trading-desk-crew-$VERSION.zip"
