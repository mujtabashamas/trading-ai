#!/usr/bin/env python3
"""Day-level risk state from the trade journal. Advisory only: it cannot block a trade.

Usage:
  python3 -I trading-crew/tools/risk-check.py [options]

Options (all have defaults; the trader profile is the source of the real values):
  --journal PATH          journal CSV (default trading-crew/workspace/journal.csv)
  --max-trades N          trades allowed per day (default 5)
  --stop-win USD          stop the day at this profit (default 200)
  --stop-loss USD         stop the day at this loss, give a positive number (default 100)
  --max-consecutive N     stop after this many losses in a row (default 2)
  --cooldown-min N        minutes to wait after a loss (default 15)
  --risk-per-trade USD    planned risk for one trade (default 20)
  --max-lot X             lot cap (default 0.10)
  --min-lot X             smallest lot the broker allows (default 0.01)
  --lot-step X            lot step (default 0.01)
  --point-value USD       dollars per point per 1.0 lot (default 100, gold)
  --stop-points P         planned stop distance in points; adds a lot suggestion
  --lot X                 the lot you are about to trade; adds a lot gate (STOP if it is above the cap or risks more than the day has left)
  --max-trade-risk USD    hardest dollars one trade may risk, used by the lot gate (default 0 = off)
  --half-after-win USD    if the last trading day made at least this much, today's lot cap is halved (default 0 = off)
  --tz-offset H           hours from UTC for the trader's day (default 0)
  --now ISO               TEST ONLY: pretend it is this UTC time. Never use it for a real check; the output is marked as overridden

Journal columns used: date_utc, time_utc, planned_risk_usd, result_usd. A row with an empty
result_usd is an open trade. Prints one JSON object: state GO / CAUTION / STOP, reasons, numbers.
Descriptive: it says where today stands against the trader's own limits, nothing about the market.
"""
import argparse
import csv
import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path


def positive(name):
    """argparse type: a number above zero, with a plain error message (a trader may type -60 for a loss)."""
    def conv(text):
        try:
            v = float(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"{name} must be a number, got {text!r}")
        if v <= 0:
            raise argparse.ArgumentTypeError(f"{name} must be above zero (give a loss as a positive number, for example 100), got {text}")
        return v
    return conv


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    root = Path(__file__).resolve().parents[1]
    p.add_argument("--journal", default=str(root / "workspace" / "journal.csv"))
    p.add_argument("--max-trades", type=int, default=5)
    p.add_argument("--stop-win", type=positive("--stop-win"), default=200.0)
    p.add_argument("--stop-loss", type=positive("--stop-loss"), default=100.0)
    p.add_argument("--max-consecutive", type=int, default=2)
    p.add_argument("--cooldown-min", type=int, default=15)
    p.add_argument("--risk-per-trade", type=positive("--risk-per-trade"), default=20.0)
    p.add_argument("--max-lot", type=positive("--max-lot"), default=0.10)
    p.add_argument("--min-lot", type=positive("--min-lot"), default=0.01)
    p.add_argument("--lot-step", type=positive("--lot-step"), default=0.01)
    p.add_argument("--point-value", type=positive("--point-value"), default=100.0)
    p.add_argument("--stop-points", type=positive("--stop-points"), default=None)
    p.add_argument("--lot", type=positive("--lot"), default=None)
    p.add_argument("--half-after-win", type=float, default=0.0)
    p.add_argument("--max-trade-risk", type=float, default=0.0)
    p.add_argument("--tz-offset", type=float, default=0.0)
    p.add_argument("--now", default=None)
    return p.parse_args(argv)


def read_trades(path, tz_offset):
    """Journal rows as dicts with a UTC datetime and a float result (None if still open)."""
    trades = []
    p = Path(path)
    if not p.exists():
        return trades
    with p.open(newline="") as f:
        for row in csv.DictReader(f):
            d, t = (row.get("date_utc") or "").strip(), (row.get("time_utc") or "").strip()
            if not d:
                continue
            try:
                when = datetime.fromisoformat(f"{d}T{t or '00:00'}").replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            res = (row.get("result_usd") or "").strip()
            trades.append({"when": when, "result": float(res) if res not in ("", None) else None})
    trades.sort(key=lambda x: x["when"])
    return trades


def local_day(dt, tz_offset):
    return (dt + timedelta(hours=tz_offset)).date()


def floor_to_step(x, step):
    return math.floor(x / step + 1e-9) * step


def assess(trades, now, a):
    today = local_day(now, a.tz_offset)
    todays = [t for t in trades if local_day(t["when"], a.tz_offset) == today]
    closed = [t for t in todays if t["result"] is not None]
    open_trades = [t for t in todays if t["result"] is None]
    pnl = round(sum(t["result"] for t in closed), 2)

    streak = 0
    for t in reversed(closed):
        if t["result"] < 0:
            streak += 1
        else:
            break

    last_loss = next((t for t in reversed(closed) if t["result"] < 0), None)
    cooldown_until = None
    if last_loss and closed and closed[-1] is last_loss:  # only counts if the latest closed trade was the loss
        until = last_loss["when"] + timedelta(minutes=a.cooldown_min)
        if until > now:
            cooldown_until = until

    # Good-day rule: overconfidence follows a big win, so the day after one is half size.
    cap = a.max_lot
    prev_day_pnl = None
    prior_days = sorted({local_day(t["when"], a.tz_offset) for t in trades if local_day(t["when"], a.tz_offset) < today and t["result"] is not None})
    if prior_days:
        last_day = prior_days[-1]
        prev_day_pnl = round(sum(t["result"] for t in trades if local_day(t["when"], a.tz_offset) == last_day and t["result"] is not None), 2)
    halved = bool(a.half_after_win > 0 and prev_day_pnl is not None and prev_day_pnl >= a.half_after_win)
    if halved:
        cap = max(a.min_lot, floor_to_step(a.max_lot / 2, a.lot_step))

    stop, caution = [], []
    if pnl <= -a.stop_loss:
        stop.append(f"Day loss limit reached: {pnl:+.2f} against -{a.stop_loss:.0f}.")
    if pnl >= a.stop_win:
        stop.append(f"Day profit target reached: {pnl:+.2f} against +{a.stop_win:.0f}. Stop and keep it.")
    if len(todays) >= a.max_trades:
        stop.append(f"Trade limit reached: {len(todays)} of {a.max_trades}.")
    if streak >= a.max_consecutive:
        stop.append(f"{streak} losses in a row (limit {a.max_consecutive}).")
    loss_left = max(0.0, round(a.stop_loss + min(pnl, 0.0), 2))
    gate = None
    if a.lot is not None:
        gate = {"lot": a.lot, "cap": round(cap, 4), "ok": True}
        if a.lot > cap + 1e-9:
            gate["ok"] = False
            why = " (halved: the last trading day made " + f"{prev_day_pnl:+.2f})" if halved else ""
            stop.append(f"Lot gate: {a.lot:g} is above today's cap of {cap:g}{why}.")
        if a.stop_points is not None:
            at_risk = round(a.lot * a.stop_points * a.point_value, 2)
            gate["risk_usd_at_lot"] = at_risk
            if a.max_trade_risk > 0 and at_risk > a.max_trade_risk + 1e-9:
                gate["ok"] = False
                stop.append(f"Lot gate: {a.lot:g} lot with a {a.stop_points:g} point stop risks ${at_risk:.0f}, above your ${a.max_trade_risk:.0f} limit for one trade.")
            elif at_risk > loss_left + 1e-9:
                gate["ok"] = False
                stop.append(f"Lot gate: {a.lot:g} lot with a {a.stop_points:g} point stop risks ${at_risk:.0f}, more than the ${loss_left:.0f} the day has left.")
    if not stop:
        if halved:
            caution.append(f"Good-day rule: the last trading day made {prev_day_pnl:+.2f}, so today's lot cap is {cap:g} (half).")
        if cooldown_until:
            wait = max(1, math.ceil((cooldown_until - now).total_seconds() / 60))
            caution.append(f"Cool-down after a loss: wait about {wait} more minute(s) (until {cooldown_until:%H:%M} UTC).")
        if pnl < 0 and -pnl >= 0.6 * a.stop_loss:
            caution.append(f"{-pnl / a.stop_loss:.0%} of the day loss budget is used.")
        if len(todays) == a.max_trades - 1:
            caution.append("One trade left today.")
        if streak == a.max_consecutive - 1 and streak > 0:
            caution.append(f"{streak} loss in a row; one more stops the day.")
        if open_trades:
            caution.append(f"{len(open_trades)} trade(s) still open in the journal.")
        future = [t for t in todays if t["when"] > now]
        if future:
            caution.append(f"{len(future)} journal row(s) are dated after now (UTC). Check the times in the journal; a timezone mistake would hide trades.")

    state = "STOP" if stop else ("CAUTION" if caution else "GO")
    loss_budget_left = loss_left
    out = {
        "state": state,
        "reasons": stop or caution,
        "day": str(today),
        "trades_today": len(todays),
        "trades_left": max(0, a.max_trades - len(todays)),
        "open_trades": len(open_trades),
        "pnl_today": pnl,
        "consecutive_losses": streak,
        "loss_budget_left": loss_budget_left,
        "cooldown_until_utc": cooldown_until.strftime("%Y-%m-%dT%H:%M:%S") if cooldown_until else None,
        "lot_cap_today": round(cap, 4),
        "previous_day_pnl": prev_day_pnl,
    }
    if gate is not None:
        out["lot_gate"] = gate

    if a.stop_points is not None:
        risk = min(a.risk_per_trade, loss_budget_left)
        raw = risk / (a.stop_points * a.point_value) if a.stop_points > 0 else 0.0
        lot = min(floor_to_step(raw, a.lot_step), cap)
        lot = round(lot, 4)
        ok = lot >= a.min_lot - 1e-9
        out["sizing"] = {
            "stop_points": a.stop_points,
            "risk_usd_allowed": round(risk, 2),
            "lot": lot if ok else 0.0,
            "risk_usd_at_lot": round(lot * a.stop_points * a.point_value, 2) if ok else 0.0,
            "verdict": "ok" if ok else "skip: even the smallest lot risks more than allowed for this stop",
            "capped_by_max_lot": raw > cap,
        }
    return out


def main(argv=None):
    a = parse_args(argv)
    now = datetime.fromisoformat(a.now).replace(tzinfo=timezone.utc) if a.now else datetime.now(timezone.utc)
    out = assess(read_trades(a.journal, a.tz_offset), now, a)
    if a.now:  # --now is for tests only: never let an overridden clock look like a real answer
        out["clock_overridden"] = True
        out["reasons"].insert(0, "The clock was overridden with --now (test mode). This is NOT the real day. Re-run without --now.")
        if out["state"] == "GO":
            out["state"] = "CAUTION"
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
