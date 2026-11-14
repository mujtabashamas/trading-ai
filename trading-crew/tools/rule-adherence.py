#!/usr/bin/env python3
"""Rule-adherence report: score every closed trade in the journal against your own limits.

Usage:
  python3 -I trading-crew/tools/rule-adherence.py [journal.csv] [limit flags]

Limit flags: --max-trades, --max-consecutive, --cooldown-min, --risk-per-trade, --max-lot, --stop-loss,
--stop-win, --tz-offset (the same values as the profile's limits table). Journal columns used: date_utc,
time_utc, lots, planned_risk_usd, result_usd.

A trade is flagged when, at the time it was taken (by journal order within a trading day), it:
  - used a lot above your lot cap,
  - planned more risk than your risk per trade (10 percent tolerance),
  - lost more than 10 percent over its own planned risk,
  - was the (max-trades + 1)th or later of the day,
  - came after max-consecutive losses in a row that day,
  - came after the day's loss limit or profit target was reached,
  - came less than cooldown-min minutes after the previous trade's journal time when that trade was a loss.
Counts and money only. It does not say why a rule was broken, and journal times are one time per trade, so the
cool-down check is approximate. Small samples prove nothing: every number comes with its count.
"""
import argparse
import csv
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path


def positive(name):
    def conv(text):
        try:
            v = float(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"{name} must be a number, got {text!r}")
        if v <= 0:
            raise argparse.ArgumentTypeError(f"{name} must be above zero, got {text}")
        return v
    return conv


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    root = Path(__file__).resolve().parents[1]
    p.add_argument("journal", nargs="?", default=str(root / "workspace" / "journal.csv"))
    p.add_argument("--max-trades", type=int, default=5)
    p.add_argument("--max-consecutive", type=int, default=2)
    p.add_argument("--cooldown-min", type=int, default=15)
    p.add_argument("--risk-per-trade", type=positive("--risk-per-trade"), default=20.0)
    p.add_argument("--max-lot", type=positive("--max-lot"), default=0.10)
    p.add_argument("--stop-loss", type=positive("--stop-loss"), default=100.0)
    p.add_argument("--stop-win", type=positive("--stop-win"), default=200.0)
    p.add_argument("--tz-offset", type=float, default=0.0)
    return p.parse_args(argv)


def read_rows(path):
    rows = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            try:
                result = float(r["result_usd"])
                when = datetime.fromisoformat(f"{r['date_utc'].strip()}T{(r.get('time_utc') or '00:00').strip()}").replace(tzinfo=timezone.utc)
            except (KeyError, TypeError, ValueError):
                continue
            def num(key):
                try:
                    return float(r.get(key) or "")
                except ValueError:
                    return None
            rows.append({"when": when, "lots": num("lots"), "planned": num("planned_risk_usd"), "result": result})
    return rows


def evaluate(rows, a):
    """Return (per_trade_flags, summary). Trades are taken in journal order within each trading day."""
    by_day = {}
    for i, r in enumerate(rows):
        day = (r["when"] + timedelta(hours=a.tz_offset)).date()
        by_day.setdefault(day, []).append((i, r))
    flags = {}
    for day, items in by_day.items():
        items.sort(key=lambda x: x[1]["when"])
        pnl, streak, prev = 0.0, 0, None
        for n, (i, r) in enumerate(items, start=1):
            f = []
            if r["lots"] is not None and r["lots"] > a.max_lot + 1e-9:
                f.append("lot above cap")
            if r["planned"] is not None and r["planned"] > a.risk_per_trade * 1.1:
                f.append("planned risk above limit")
            if r["planned"] and r["result"] < 0 and -r["result"] > r["planned"] * 1.1:
                f.append("loss bigger than planned")
            if n > a.max_trades:
                f.append("beyond trades-a-day limit")
            if streak >= a.max_consecutive:
                f.append("taken after the losses-in-a-row stop")
            if pnl <= -a.stop_loss:
                f.append("taken after the day loss limit")
            if pnl >= a.stop_win:
                f.append("taken after the day profit target")
            if prev is not None and prev["result"] < 0 and (r["when"] - prev["when"]) < timedelta(minutes=a.cooldown_min):
                f.append("inside the cool-down after a loss")
            flags[i] = f
            pnl += r["result"]
            streak = streak + 1 if r["result"] < 0 else 0
            prev = r
    flagged = [i for i, f in flags.items() if f]
    clean = [i for i, f in flags.items() if not f]
    by_rule = {}
    for f in flags.values():
        for x in f:
            by_rule[x] = by_rule.get(x, 0) + 1
    net = lambda idx: round(sum(rows[i]["result"] for i in idx), 2)
    summary = {
        "trades": len(rows), "clean": len(clean), "flagged": len(flagged),
        "adherence_pct": round(100 * len(clean) / len(rows), 1) if rows else None,
        "net_clean": net(clean), "net_flagged": net(flagged), "by_rule": dict(sorted(by_rule.items())),
    }
    return flags, summary


def main(argv=None):
    a = parse_args(argv)
    if not Path(a.journal).is_file():
        sys.exit(f"Cannot find the journal file: {a.journal}")
    rows = read_rows(a.journal)
    if not rows:
        print("No closed trades in the journal yet.")
        return
    flags, s = evaluate(rows, a)
    print(f"{s['trades']} closed trades: {s['clean']} followed every rule, {s['flagged']} broke at least one ({s['adherence_pct']}% clean)")
    print(f"Net of clean trades {s['net_clean']:+.2f}; net of flagged trades {s['net_flagged']:+.2f}")
    if s["by_rule"]:
        print("\nRules broken (count):")
        for k, v in s["by_rule"].items():
            print(f"  {k}: {v}")
        print("\nFlagged trades:")
        for i, f in flags.items():
            if f:
                r = rows[i]
                print(f"  {r['when']:%Y-%m-%d %H:%M} UTC  result {r['result']:+.2f}  ({'; '.join(f)})")
    if s["trades"] < 30:
        print(f"\nNote: only {s['trades']} trades. Treat every number as a pointer, not a finding.")


if __name__ == "__main__":
    main()
