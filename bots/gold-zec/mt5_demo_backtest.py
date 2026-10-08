#!/usr/bin/env python3
"""Smoke-test the exact AcmeDemoBot entry rules on cached Vantage M15 bars.

This is an execution-readiness check for the demo EAs. It is deliberately kept
separate from the longer Binance ZEC and GC=F strategy research and does not
establish a live-trading edge.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd
from ta.momentum import RSIIndicator
from ta.trend import ADXIndicator, EMAIndicator
from ta.volatility import AverageTrueRange


ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "apps" / "dashboard" / ".data"
OUTPUT = ROOT / "apps" / "dashboard" / "data" / "mt5-demo-ea.json"


def load(instrument: str) -> pd.DataFrame:
    prefix = "mt5" if instrument == "GOLD" else "mt5-zec"
    rows = json.loads((DATA_DIR / f"{prefix}-15m-bars.json").read_text())
    frame = pd.DataFrame(rows).sort_values("time").drop_duplicates("time").reset_index(drop=True)
    frame["timestamp"] = pd.to_datetime(frame.time, unit="s", utc=True)
    frame["ema8"] = EMAIndicator(frame.close, 8).ema_indicator()
    frame["ema21"] = EMAIndicator(frame.close, 21).ema_indicator()
    frame["ema55"] = EMAIndicator(frame.close, 55).ema_indicator()
    frame["rsi"] = RSIIndicator(frame.close, 14).rsi()
    frame["atr"] = AverageTrueRange(frame.high, frame.low, frame.close, 14).average_true_range()
    frame["adx"] = ADXIndicator(frame.high, frame.low, frame.close, 14).adx()
    return frame


def signal(frame: pd.DataFrame, i: int, instrument: str) -> str:
    row, previous = frame.iloc[i], frame.iloc[i - 1]
    if instrument == "GOLD":
        if row.ema21 > row.ema55 and previous.close < previous.ema21 and row.close > row.ema21 and 45 <= row.rsi <= 68:
            return "LONG"
        if row.ema21 < row.ema55 and previous.close > previous.ema21 and row.close < row.ema21 and 32 <= row.rsi <= 55:
            return "SHORT"
        return "WAIT"
    prior = frame.iloc[i - 20:i]
    if row.adx >= 20 and row.close > prior.high.max() and row.ema8 > row.ema21 > row.ema55 and row.rsi < 75:
        return "LONG"
    if row.adx >= 20 and row.close < prior.low.min() and row.ema8 < row.ema21 < row.ema55 and row.rsi > 25:
        return "SHORT"
    return "WAIT"


def run(instrument: str) -> dict:
    frame = load(instrument)
    trades = []
    i = 55
    while i < len(frame) - 1:
        side = signal(frame, i, instrument)
        if side == "WAIT" or not pd.notna(frame.iloc[i].atr) or frame.iloc[i].atr <= 0:
            i += 1
            continue
        entry_i = i + 1
        entry = float(frame.iloc[entry_i].open)
        risk = float(frame.iloc[i].atr) * 1.5
        stop = entry - risk if side == "LONG" else entry + risk
        target = entry + 2 * risk if side == "LONG" else entry - 2 * risk
        exit_i = None
        result_r = None
        for j in range(entry_i, len(frame)):
            bar = frame.iloc[j]
            stop_hit = bar.low <= stop if side == "LONG" else bar.high >= stop
            target_hit = bar.high >= target if side == "LONG" else bar.low <= target
            if stop_hit:  # Conservative when both levels occur inside one candle.
                exit_i, result_r = j, -1.0
                break
            if target_hit:
                exit_i, result_r = j, 2.0
                break
        if exit_i is None:
            break
        trades.append({"signal_index": i, "entry_index": entry_i, "exit_index": exit_i, "side": side, "r": result_r})
        i = exit_i + 1

    split = int(len(frame) * 0.7)

    def metrics(items: list[dict]) -> dict:
        values = [item["r"] for item in items]
        return {
            "trades": len(values),
            "win_rate_pct": round(100 * sum(value > 0 for value in values) / len(values), 1) if values else None,
            "expectancy_r": round(sum(values) / len(values), 3) if values else None,
            "net_r": round(sum(values), 2),
        }

    return {
        "instrument": instrument,
        "product": "Vantage Markets demo XAUUSD CFD" if instrument == "GOLD" else "Vantage Markets demo ZECUSD CFD",
        "timeframe": "15m",
        "bars": len(frame),
        "from": frame.timestamp.iloc[0].isoformat(),
        "to": frame.timestamp.iloc[-1].isoformat(),
        "method": "Completed-bar signal; next-bar-open entry; 1.5 ATR stop; 2R target; stop-first same-bar resolution; one position at a time; no costs.",
        "training": metrics([trade for trade in trades if trade["entry_index"] < split]),
        "holdout": metrics([trade for trade in trades if trade["entry_index"] >= split]),
        "all": metrics(trades),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    report = {
        "status": "demo smoke test only",
        "warning": "Short, overlapping broker-demo windows and zero-cost results do not validate either EA or support live use.",
        "results": {instrument: run(instrument) for instrument in ("GOLD", "ZEC")},
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
