#!/usr/bin/env bash
# Build the Trading Desk Crew: Risk & Journal release: Marshal + Mentor only, with no TradingView or network connection.
# Usage: trading-crew/scripts/build-release-risk-journal.sh
# Output: dist/trading-desk-crew-risk-journal-<version>.zip
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ED="$HERE/editions/risk-journal"
VERSION="$(cat "$ED/VERSION" 2>/dev/null || echo 0.1.0)"
OUT="$HERE/../dist/trading-desk-crew-risk-journal-$VERSION"

rm -rf "$OUT"
C="$OUT/trading-crew"
mkdir -p "$C/agents" "$C/commands" "$C/profile" "$C/tools" "$C/tests" "$C/guides/agents" "$C/evidence" "$C/workspace/daily"

cp "$ED"/agents/*.md "$C/agents/"
cp "$ED"/commands/*.md "$C/commands/"
cp "$ED"/profile/*.md "$C/profile/"
cp "$HERE"/tools/risk-check.py "$HERE"/tools/journal-review.py "$HERE"/tools/pre-trade.py "$HERE"/tools/rule-adherence.py "$C/tools/"
cp "$HERE"/tests/test_risk_check.py "$HERE"/tests/test_journal_review.py "$HERE"/tests/test_pre_trade.py "$HERE"/tests/test_rule_adherence.py "$C/tests/"
cp "$ED"/guides/*.md "$C/guides/"
cp "$ED"/guides/agents/*.md "$C/guides/agents/"
cp "$ED"/evidence/*.md "$C/evidence/"
cp "$ED"/CHANGELOG.md "$ED"/LICENSE-TERMS.md "$ED"/DISCLAIMER.md "$C/"
cp "$ED"/README.md "$OUT/README.md"
cp "$ED"/install.sh "$OUT/install.sh"
head -1 "$HERE/workspace/journal.csv" > "$C/workspace/journal.csv"   # header only, never the rows
cp "$HERE"/workspace/sample-journal.csv "$C/workspace/"
touch "$C/workspace/daily/.gitkeep"

# Personal or third-party content must not ship.
if grep -r -l -E "00000000|Vantage|VANTAGE|Source Channel|learning/youtube|/Users/" "$OUT" >/dev/null 2>&1; then
  echo "Release check FAILED: personal or third-party content in:" >&2
  grep -r -l -E "00000000|Vantage|VANTAGE|Source Channel|learning/youtube|/Users/" "$OUT" >&2; exit 1
fi
# This edition must have no TradingView or network connection of any kind.
if grep -r -l -E "mcp__|trading-crew-mcp|get_quote|list_fires|chart_health|webhook" "$OUT" >/dev/null 2>&1; then
  echo "Release check FAILED: a connection or tool reference in:" >&2
  grep -r -l -E "mcp__|trading-crew-mcp|get_quote|list_fires|chart_health|webhook" "$OUT" >&2; exit 1
fi
# Unfinished placeholders must not ship.
if [ -z "${ALLOW_PLACEHOLDERS:-}" ] && grep -r -l -E "<!--EXAMPLE-->|placeholder, filled in|DRAFT: have a lawyer review|to be decided by the seller" "$OUT" >/dev/null 2>&1; then
  echo "Release check FAILED: unfinished placeholders in:" >&2; grep -r -l -E "<!--EXAMPLE-->|placeholder, filled in|DRAFT: have a lawyer review|to be decided by the seller" "$OUT" >&2; exit 1
fi
# The release must pass its own tests from inside the package.
(cd "$C" && python3 -I -m unittest discover -s tests >/dev/null 2>&1) || { echo "Release tests FAILED inside the package. Nothing was zipped." >&2; exit 1; }

find "$OUT" -name __pycache__ -type d -prune -exec rm -rf {} +
(cd "$OUT/.." && rm -f "trading-desk-crew-risk-journal-$VERSION.zip" && zip -q -r "trading-desk-crew-risk-journal-$VERSION.zip" "trading-desk-crew-risk-journal-$VERSION")
echo "Built dist/trading-desk-crew-risk-journal-$VERSION.zip"
