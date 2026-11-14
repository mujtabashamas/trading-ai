#!/usr/bin/env python3
"""Pre-trade gate: check a trade you are thinking of against your own limits, from numbers only (no chart).

Usage:
  python3 -I trading-crew/tools/pre-trade.py --side sell --entry 3912 --stop 3921 [--target 3892] [limits...]

It takes the same limit flags as risk-check.py (--max-trades, --stop-win, --stop-loss, --max-consecutive,
--cooldown-min, --risk-per-trade, --max-lot, --min-lot, --lot-step, --point-value, --tz-offset, --journal)
and adds --min-rr (smallest reward-to-risk you accept; 0 = off, the default).

It reports the stop distance, the lot, the dollars at risk at that lot, reward to risk, today's state from the
journal, and a verdict: GO, CAUTION or STOP. STOP when the day is stopped or the smallest lot risks too much.
This is arithmetic on your own plan and your own limits. It does not say whether the setup is good, and it
cannot place or block a trade.
"""
import argparse
import importlib.util
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

_spec = importlib.util.spec_from_file_location("risk_check", Path(__file__).resolve().parent / "risk-check.py")
rc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rc)


def parse(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--side", required=True, choices=["buy", "sell"])
    p.add_argument("--entry", required=True, type=float)
    p.add_argument("--stop", required=True, type=float)
    p.add_argument("--target", type=float, default=None)
    p.add_argument("--min-rr", type=float, default=0.0, help="smallest reward to risk you accept; 0 = off")
    known, rest = p.parse_known_args(argv)
    limits = rc.parse_args(rest)  # the same limit flags and validation as risk-check.py
    return known, limits


def gate(known, limits, trades, now):
    """Return the gate result as a dict. Raises ValueError for an impossible trade."""
    side, entry, stop, target = known.side, known.entry, known.stop, known.target
    if side == "buy" and not stop < entry:
        raise ValueError("For a buy the stop must be below the entry.")
    if side == "sell" and not stop > entry:
        raise ValueError("For a sell the stop must be above the entry.")
    if target is not None:
        if side == "buy" and not target > entry:
            raise ValueError("For a buy the target must be above the entry.")
        if side == "sell" and not target < entry:
            raise ValueError("For a sell the target must be below the entry.")

    stop_points = round(abs(entry - stop), 4)
    limits.stop_points = stop_points
    day = rc.assess(trades, now, limits)
    sizing = day["sizing"]
    out = {
        "side": side, "entry": entry, "stop": stop, "target": target,
        "stop_points": stop_points,
        "target_points": round(abs(target - entry), 4) if target is not None else None,
        "reward_to_risk": round(abs(target - entry) / stop_points, 2) if target is not None else None,
        "lot": sizing["lot"], "risk_usd_at_lot": sizing["risk_usd_at_lot"], "risk_usd_allowed": sizing["risk_usd_allowed"],
        "day_state": day["state"], "day_reasons": day["reasons"],
        "trades_left": day["trades_left"], "loss_budget_left": day["loss_budget_left"],
    }
    stop_reasons, caution = [], []
    if day["state"] == "STOP":
        stop_reasons.append("The day is already stopped by your own limits: " + "; ".join(day["reasons"]))
    if sizing["lot"] <= 0:
        stop_reasons.append("Even the smallest lot risks more than your limits allow for this stop distance.")
    if day["state"] == "CAUTION":
        caution.extend(day["reasons"])
    if sizing["capped_by_max_lot"]:
        caution.append("The lot is held down by your lot cap.")
    if known.min_rr > 0 and out["reward_to_risk"] is not None and out["reward_to_risk"] < known.min_rr:
        caution.append(f"Reward to risk {out['reward_to_risk']} is below your minimum of {known.min_rr}.")
    if known.min_rr > 0 and out["reward_to_risk"] is None:
        caution.append("No target given, so reward to risk could not be checked against your minimum.")
    out["verdict"] = "STOP" if stop_reasons else ("CAUTION" if caution else "GO")
    out["reasons"] = stop_reasons or caution
    return out


def main(argv=None):
    known, limits = parse(argv)
    now = datetime.now(timezone.utc)
    trades = rc.read_trades(limits.journal, limits.tz_offset)
    try:
        out = gate(known, limits, trades, now)
    except ValueError as e:
        sys.exit(f"pre-trade.py: {e}")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
