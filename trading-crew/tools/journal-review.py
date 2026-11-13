#!/usr/bin/env python3
"""Review the trade journal: win rate, size of wins and losses, lot size, days, trade after a loss, planned vs actual.

Usage: python3 -I trading-crew/tools/journal-review.py [journal.csv]

Journal columns used: date_utc, lots, planned_risk_usd, result_usd (open trades with no result are skipped).
Descriptive only: counts and averages from your own trades. Small samples prove nothing, so every number
comes with its count.
"""
import csv
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path


def read_rows(path):
    rows = []
    p = Path(path)
    if not p.exists():
        return rows
    with p.open(newline="") as f:
        for r in csv.DictReader(f):
            try:
                result = float(r["result_usd"])
            except (KeyError, TypeError, ValueError):
                continue
            def num(key):
                try:
                    return float(r.get(key) or "")
                except ValueError:
                    return None
            rows.append({"date": r.get("date_utc", ""), "time": r.get("time_utc", ""), "lots": num("lots"),
                         "planned": num("planned_risk_usd"), "result": result})
    return rows


def review(rows):
    out = {"n": len(rows)}
    if not rows:
        return out
    res = [r["result"] for r in rows]
    wins = [x for x in res if x > 0]
    losses = [x for x in res if x < 0]
    out.update(net=round(sum(res), 2), wins=len(wins), losses=len(losses), win_rate=round(100 * len(wins) / len(res), 1))
    if wins and losses:
        aw, al = st.mean(wins), st.mean(losses)
        out.update(avg_win=round(aw, 2), avg_loss=round(al, 2), breakeven_win_rate=round(100 * -al / (aw - al), 1))

    by_lot = defaultdict(list)
    for r in rows:
        by_lot[r["lots"]].append(r["result"])
    out["by_lot"] = {str(k): {"n": len(v), "net": round(sum(v), 2)} for k, v in sorted(by_lot.items(), key=lambda kv: (kv[0] is None, kv[0]))}

    by_day = defaultdict(list)
    for r in rows:
        by_day[r["date"]].append(r["result"])
    out["by_day"] = {d: {"n": len(v), "net": round(sum(v), 2)} for d, v in sorted(by_day.items())}

    after_loss = [res[i + 1] for i in range(len(res) - 1) if res[i] < 0]
    after_win = [res[i + 1] for i in range(len(res) - 1) if res[i] > 0]
    out["after_loss"] = {"n": len(after_loss), "net": round(sum(after_loss), 2), "avg": round(st.mean(after_loss), 2) if after_loss else None}
    out["after_win"] = {"n": len(after_win), "net": round(sum(after_win), 2), "avg": round(st.mean(after_win), 2) if after_win else None}

    # Planned vs actual: a loss bigger than the planned risk means the stop was moved, the exit was late, or the lot was bigger.
    over = [r for r in rows if r["result"] < 0 and r["planned"] and -r["result"] > r["planned"] * 1.1]
    with_plan = [r for r in rows if r["result"] < 0 and r["planned"]]
    out["losses_bigger_than_planned"] = {"n": len(over), "of_losses_with_a_plan": len(with_plan)}
    return out


def main():
    args = sys.argv[1:]
    if args and args[0] in ("-h", "--help"):
        print(__doc__)
        return
    path = args[0] if args else str(Path(__file__).resolve().parents[1] / "workspace" / "journal.csv")
    if not Path(path).is_file():
        sys.exit(f"Cannot find the journal file: {path}")
    r = review(read_rows(path))
    if r["n"] == 0:
        print("No closed trades in the journal yet.")
        return
    print(f"{r['n']} closed trades, net {r['net']:+.2f}, win rate {r['win_rate']}% ({r['wins']} wins, {r['losses']} losses)")
    if "avg_win" in r:
        print(f"average win {r['avg_win']:+.2f}, average loss {r['avg_loss']:+.2f}, break-even win rate at that size {r['breakeven_win_rate']}%")
    print("\nBy lot size:")
    for k, v in r["by_lot"].items():
        print(f"  {k:>6}  n={v['n']:<3} net={v['net']:+.2f}")
    print("\nBy day:")
    for d, v in r["by_day"].items():
        print(f"  {d}  n={v['n']:<3} net={v['net']:+.2f}")
    for label, key in (("after a loss", "after_loss"), ("after a win", "after_win")):
        v = r[key]
        print(f"\nTrade {label}: n={v['n']} net={v['net']:+.2f} avg={v['avg']}")
    b = r["losses_bigger_than_planned"]
    print(f"\nLosses more than 10% bigger than planned: {b['n']} of {b['of_losses_with_a_plan']} losses that had a plan")
    if r["n"] < 30:
        print(f"\nNote: only {r['n']} trades. Treat every number as a pointer, not a finding.")


if __name__ == "__main__":
    main()
