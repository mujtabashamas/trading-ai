#!/usr/bin/env python3
"""Money register: what you put in, what you took out, and how far the goal fund is.

Two commands:

  python3 -I trading-crew/tools/register.py add --kind KIND --amount USD [--date YYYY-MM-DD] [--account NAME] [--note TEXT]
  python3 -I trading-crew/tools/register.py status [--base USD] [--spend-pct N] [--goal USD]

Kinds (amounts are positive numbers):
  deposit   money you put into the trading account
  equity    the account's equity right now (a snapshot; the latest one per account counts)
  spend     profit you took out to use
  goal      profit you took out and set aside for the goal

Status prints one JSON object. The rule it applies: the trading account keeps a base amount; profit
above the base is swept out each week, split between money to use and money for the goal. It cannot
move any money; it says what the rule says today. Descriptive arithmetic, not advice.

Options for status (the trader profile holds the real values):
  --base USD        the amount that stays in the trading account (default 1000)
  --spend-pct N     share of swept profit you may use, 0 to 100 (default 30); the rest goes to the goal
  --goal USD        the goal fund target (default 100000)
  --register PATH   the register CSV (default trading-crew/workspace/register.csv)
"""
import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path

KINDS = ("deposit", "equity", "spend", "goal")
HEADER = ["date", "kind", "amount_usd", "account", "note"]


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


def percent(text):
    try:
        v = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"--spend-pct must be a number from 0 to 100, got {text!r}")
    if not 0 <= v <= 100:
        raise argparse.ArgumentTypeError(f"--spend-pct must be from 0 to 100, got {text}")
    return v


def parse_args(argv=None):
    root = Path(__file__).resolve().parents[1]
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--register", default=str(root / "workspace" / "register.csv"))
    sub = p.add_subparsers(dest="cmd", required=True)
    add = sub.add_parser("add")
    add.add_argument("--kind", required=True, choices=KINDS)
    add.add_argument("--amount", required=True, type=positive("--amount"))
    add.add_argument("--date", default=None)
    add.add_argument("--account", default="main")
    add.add_argument("--note", default="")
    st = sub.add_parser("status")
    st.add_argument("--base", type=positive("--base"), default=1000.0)
    st.add_argument("--spend-pct", type=percent, default=30.0)
    st.add_argument("--goal", type=positive("--goal"), default=100000.0)
    return p.parse_args(argv)


def read_rows(path):
    p = Path(path)
    if not p.exists():
        return []
    rows = []
    with p.open(newline="") as f:
        for n, row in enumerate(csv.DictReader(f), start=2):
            kind = (row.get("kind") or "").strip().lower()
            if kind not in KINDS:
                raise ValueError(f"register line {n}: kind must be one of {', '.join(KINDS)}, got {kind!r}")
            try:
                amount = float(row.get("amount_usd") or "")
            except ValueError:
                raise ValueError(f"register line {n}: amount_usd must be a number")
            rows.append({"date": (row.get("date") or "").strip(), "kind": kind, "amount": amount,
                         "account": (row.get("account") or "main").strip() or "main", "note": row.get("note") or ""})
    return rows


def append_row(path, row):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    new = not p.exists() or p.stat().st_size == 0
    with p.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(HEADER)
        w.writerow([row["date"], row["kind"], f"{row['amount']:.2f}", row["account"], row["note"]])


def round_down_10(x):
    return float(int(x // 10) * 10)


def status(rows, base, spend_pct, goal):
    deposits = round(sum(r["amount"] for r in rows if r["kind"] == "deposit"), 2)
    spent = round(sum(r["amount"] for r in rows if r["kind"] == "spend"), 2)
    saved = round(sum(r["amount"] for r in rows if r["kind"] == "goal"), 2)
    latest = {}
    for r in rows:  # file order is time order; the last snapshot per account wins
        if r["kind"] == "equity":
            latest[r["account"]] = r
    equity = round(sum(r["amount"] for r in latest.values()), 2)
    out = {
        "equity_now": equity if latest else None,
        "equity_as_of": max((r["date"] for r in latest.values()), default=None),
        "deposited": deposits,
        "taken_out_to_use": spent,
        "set_aside_for_goal": saved,
        "goal": goal,
        "goal_progress_pct": round(100 * saved / goal, 2),
        "goal_left": round(max(0.0, goal - saved), 2),
        "base_kept_in_account": base,
    }
    if not latest:
        out["note"] = "No equity snapshot yet. Add one: register.py add --kind equity --amount <equity now>."
        return out
    out["profit_to_date"] = round(equity + spent + saved - deposits, 2)
    if deposits == 0:
        out["warning"] = "No deposits recorded, so profit_to_date is just your equity. Add what you put in: register.py add --kind deposit --amount <USD>."
    above = round(equity - base, 2)
    if above >= 10:
        sweep = round_down_10(above)
        use = round_down_10(sweep * spend_pct / 100)
        out["sweep_now"] = {"above_base": above, "sweep": sweep, "to_use": use, "to_goal": round(sweep - use, 2),
                            "rule": f"keep {base:g} in the account; of what is above it, {spend_pct:g}% to use, the rest to the goal"}
    elif above >= 0:
        out["sweep_now"] = None
        out["note"] = f"Equity is within $10 of the base ({base:g}). Nothing to sweep."
    else:
        out["sweep_now"] = None
        out["note"] = f"Equity is {-above:.2f} under the base ({base:g}). Nothing to sweep. Profit above the base is what gets taken out; do not top up from the goal fund."
    return out


def main(argv=None):
    a = parse_args(argv)
    try:
        if a.cmd == "add":
            row = {"date": a.date or date.today().isoformat(), "kind": a.kind, "amount": a.amount, "account": a.account, "note": a.note}
            try:
                date.fromisoformat(row["date"])
            except ValueError:
                sys.exit(f"--date must look like 2026-11-18, got {row['date']!r}")
            append_row(a.register, row)
            print(json.dumps({"added": row, "register": a.register}, indent=2))
        else:
            print(json.dumps(status(read_rows(a.register), a.base, a.spend_pct, a.goal), indent=2))
    except ValueError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    main(sys.argv[1:])
