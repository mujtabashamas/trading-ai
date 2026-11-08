#!/usr/bin/env bash
# Weekly gold results from docs/trade-history.csv (Mon-Sun ISO weeks, counting starts at TRACK_START).
# Usage: tools/trading/weekly-report.sh [csv] [start-date]    (macOS date)
set -euo pipefail

CSV="${1:-$(dirname "$0")/../../docs/trade-history.csv}"
START="${2:-2026-11-03}"

awk -F, -v start="$START" '
function wk(d,   cmd, out) {
  cmd = "date -j -f %Y-%m-%d " d " +%G-W%V"; cmd | getline out; close(cmd); return out
}
NR > 1 && $2 == "XAUUSD" && $1 != "unknown" && $1 >= start && $4 > 0 {
  w = wk($1); n[w]++; net[w] += $9; pts[w] += $9 / ($4 * 100) * 1
  if ($9 > 0) win[w]++
  if ($4 > 0.1) over[w]++
  if (!(w in first) || $1 < first[w]) first[w] = $1
  if ($9 > best[w]) best[w] = $9
  if ($9 < worst[w]) worst[w] = $9
  day[w, $1] += $9
}
END {
  printf "%-9s %-11s %6s %5s %8s %10s %8s %9s %9s %s\n", "Week", "From", "Trades", "Wins", "WinRate", "Net $", "Points", "Best $", "Worst $", "Over0.1"
  for (w in n) {
    printf "%-9s %-11s %6d %5d %7.0f%% %10.2f %8.1f %9.2f %9.2f %d\n", w, first[w], n[w], win[w], 100 * win[w] / n[w], net[w], pts[w], best[w], worst[w], over[w]
  }
}' "$CSV" | { read -r header; echo "$header"; sort; }
