#!/usr/bin/env python3
"""Where do the losses come from? Reads docs/trade-history.csv (gold only).

Usage: python3 -I tools/trading/trade-analysis.py [csv] [symbol]

Prints: win/loss size, share of loss from the worst trades, results by lot size,
by day, by buy/sell, and what happens on the trade after a loss versus after a win.
Order of the file is taken as the order of the trades.
"""
import csv
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

csv_path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "docs" / "trade-history.csv"
symbol = sys.argv[2] if len(sys.argv) > 2 else "XAUUSD"

rows = []
for r in csv.DictReader(open(csv_path)):
    if r["symbol"] != symbol:
        continue
    try:
        r["p"] = float(r["pnl_usd"])
    except ValueError:
        continue
    rows.append(r)

if not rows:
    sys.exit(f"no {symbol} trades in {csv_path}")

wins = [r["p"] for r in rows if r["p"] > 0]
losses = [r["p"] for r in rows if r["p"] < 0]
net = sum(r["p"] for r in rows)
print(f"{symbol}: {len(rows)} trades, net {net:.1f}, win rate {100 * len(wins) / len(rows):.1f}%")
if wins and losses:
    aw, al = st.mean(wins), st.mean(losses)
    be = -al / (aw - al) * 100
    print(f"avg win {aw:.2f}, avg loss {al:.2f}, break-even win rate {be:.1f}%")
    print(f"avg loss needed to break even at this win rate: {-aw * len(wins) / len(losses):.2f}")

worst = sorted(losses)[:5]
print(f"5 worst losses {worst} = {100 * sum(worst) / sum(losses):.0f}% of all loss")

print("\nBy lot size:")
by_lot = defaultdict(list)
for r in rows:
    by_lot[r["lots"] or "n/a"].append(r["p"])
for k in sorted(by_lot, key=lambda x: float(x) if x != "n/a" else -1):
    v = by_lot[k]
    print(f"  {k:>5}  n={len(v):<3} net={sum(v):8.1f}  avg={st.mean(v):7.1f}  win%={100 * sum(1 for x in v if x > 0) / len(v):3.0f}")

big = [r["p"] for r in rows if r["lots"] and float(r["lots"]) >= 0.15]
small = [r["p"] for r in rows if r["lots"] and float(r["lots"]) <= 0.10]
if big and small:
    print(f"  <=0.10 lot: n={len(small)} net={sum(small):.1f} win%={100 * sum(1 for x in small if x > 0) / len(small):.0f}")
    print(f"  >=0.15 lot: n={len(big)} net={sum(big):.1f} win%={100 * sum(1 for x in big if x > 0) / len(big):.0f}")

print("\nBy side:")
for s in ("Buy", "Sell"):
    v = [r["p"] for r in rows if r["side"] == s]
    if v:
        print(f"  {s:<4} n={len(v):<3} net={sum(v):8.1f} win%={100 * sum(1 for x in v if x > 0) / len(v):3.0f}")

print("\nBy day (days with 5 or more trades are marked *):")
by_day = defaultdict(list)
for r in rows:
    by_day[r["date"]].append(r["p"])
for d, v in sorted(by_day.items()):
    print(f"  {d:<10} n={len(v):<3} net={sum(v):8.1f} {'*' if len(v) >= 5 else ''}")

seq = [r["p"] for r in rows]
after_loss = [seq[i + 1] for i in range(len(seq) - 1) if seq[i] < 0]
after_win = [seq[i + 1] for i in range(len(seq) - 1) if seq[i] > 0]
print("\nNext trade after a loss / after a win:")
if after_loss:
    print(f"  after loss: n={len(after_loss)} net={sum(after_loss):.1f} avg={st.mean(after_loss):.1f}")
if after_win:
    print(f"  after win:  n={len(after_win)} net={sum(after_win):.1f} avg={st.mean(after_win):.1f}")
