#!/usr/bin/env python3
"""Run a small, predeclared stop/target sensitivity grid for ZEC or Gold.

This is a robustness report, not an optimizer. Entry rules and indicators stay
fixed; only exit distances are varied around the strategy's current values.
All candidates use the same chronological split and holdout embargo.
"""

import argparse
import csv
import json
from pathlib import Path

from backtest import load_candles, run_backtest
from strategy.indicators import add_all_indicators, add_all_emas


STOP_SCALES = (0.75, 1.0, 1.25)
TARGET_SCALES = (0.8, 1.0, 1.2)
COSTS_BPS = (0, 5, 10)


def metrics_at_cost(trades, cost_bps):
    r_values = []
    for trade in trades:
        risk_fraction = abs(trade["entry"] - trade["stop"]) / trade["entry"]
        cost_r = (cost_bps / 10_000) / risk_fraction
        r_values.append(trade["r_multiple_gross"] - cost_r)
    wins = sum(value > 0 for value in r_values)
    positive = sum(value for value in r_values if value > 0)
    negative = abs(sum(value for value in r_values if value < 0))
    return {
        "trades": len(r_values),
        "win_rate_pct": round(100 * wins / len(r_values), 2) if r_values else 0,
        "expectancy_r": round(sum(r_values) / len(r_values), 3) if r_values else 0,
        "profit_factor_r": round(positive / negative, 3) if negative else None,
    }


def run_grid(csv_path, coin, timeframe, higher_path=None, test_ratio=0.3, embargo_bars=96):
    candles = add_all_indicators(load_candles(csv_path))
    higher = load_candles(higher_path) if higher_path else None
    if higher is not None:
        higher = add_all_emas(higher)
    split = int(len(candles) * (1 - test_ratio))
    partitions = {
        "training": (candles.iloc[:split].copy(), 60),
        "holdout": (candles, split + embargo_bars),
    }
    rows = []
    for partition, (data, start_index) in partitions.items():
        for stop_scale in STOP_SCALES:
            for target_scale in TARGET_SCALES:
                summary, trades = run_backtest(
                    data, coin, timeframe, round_trip_cost_bps=0,
                    higher_tf_df=higher, evaluation_start_index=start_index,
                    stop_scale=stop_scale, target_scale=target_scale,
                )
                row = {
                    "instrument": coin,
                    "timeframe": timeframe,
                    "partition": partition,
                    "stop_scale": stop_scale,
                    "target_scale": target_scale,
                    "evaluation_start_utc": summary["start_utc"],
                }
                for cost in COSTS_BPS:
                    stats = metrics_at_cost(trades, cost)
                    for metric, value in stats.items():
                        row[f"{metric}_{cost}bps"] = value
                rows.append(row)
    return {
        "instrument": coin,
        "timeframe": timeframe,
        "source_csv": str(csv_path),
        "chronological_train_fraction": 1 - test_ratio,
        "holdout_embargo_bars": embargo_bars,
        "exit_scales_only": True,
        "stop_scales": STOP_SCALES,
        "target_scales": TARGET_SCALES,
        "cost_scenarios_bps": COSTS_BPS,
        "rows": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", help="OHLCV CSV for one instrument and timeframe")
    parser.add_argument("--coin", choices=("ZEC", "GOLD"), required=True)
    parser.add_argument("--timeframe", choices=("5m", "15m", "1h", "4h"), required=True)
    parser.add_argument("--higher-tf-csv", help="Required for ZEC 5m/15m higher-timeframe filter")
    parser.add_argument("--test-ratio", type=float, default=0.3)
    parser.add_argument("--embargo-bars", type=int, default=96)
    parser.add_argument("--output-dir", default="backtest-results/sensitivity")
    args = parser.parse_args()
    if not 0 < args.test_ratio < 1:
        parser.error("--test-ratio must be greater than 0 and less than 1")
    if args.embargo_bars < 0:
        parser.error("--embargo-bars cannot be negative")
    if args.coin == "ZEC" and args.timeframe in ("5m", "15m") and not args.higher_tf_csv:
        parser.error("ZEC 5m/15m requires --higher-tf-csv")

    result = run_grid(args.csv, args.coin, args.timeframe, args.higher_tf_csv,
                      args.test_ratio, args.embargo_bars)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{args.coin.lower()}-{args.timeframe}"
    json_path = output_dir / f"{stem}.json"
    csv_path = output_dir / f"{stem}.csv"
    json_path.write_text(json.dumps(result, indent=2) + "\n")
    with csv_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(result["rows"][0]))
        writer.writeheader()
        writer.writerows(result["rows"])
    print(f"Saved predeclared sensitivity grid to {json_path} and {csv_path}")
    for row in result["rows"]:
        print(row["partition"], f"stop={row['stop_scale']:.2f}x",
              f"target={row['target_scale']:.2f}x",
              f"trades={row['trades_5bps']}",
              f"expectancy@5bps={row['expectancy_r_5bps']:+.3f}R")


if __name__ == "__main__":
    main()
