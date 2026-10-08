#!/usr/bin/env python3
"""Fixed-rule rolling walk-forward reports for separate ZEC and Gold studies.

The entry strategy is never tuned inside this script. It uses a rolling
365-day training window followed by non-overlapping three-calendar-month test
windows, with a 96-bar embargo at each training/test boundary.
"""

import argparse
import csv
import json
from pathlib import Path

import pandas as pd

from backtest import load_candles, run_backtest
from strategy.indicators import add_all_indicators


COST_SCENARIOS_BPS = (0, 5, 10)


def walk_forward(csv_path, coin, timeframe="1h", train_days=365,
                 hold_months=3, embargo_bars=96):
    candles = add_all_indicators(load_candles(csv_path))
    first_time = candles["open_time"].iloc[0]
    last_time = candles["open_time"].iloc[-1]
    first_fold = first_time + pd.Timedelta(days=train_days)
    rows = []
    fold_start = first_fold
    fold_number = 1

    while fold_start < last_time:
        nominal_end = fold_start + pd.DateOffset(months=hold_months)
        fold_end = min(nominal_end, last_time + pd.Timedelta(seconds=1))
        coverage = (fold_end - fold_start) / (nominal_end - fold_start)
        if coverage < 0.8:
            break

        train_start = fold_start - pd.Timedelta(days=train_days)
        training = candles[(candles.open_time >= train_start) & (candles.open_time < fold_start)].copy()
        holdout = candles[(candles.open_time >= fold_start) & (candles.open_time < fold_end)].copy()
        if len(training) < 200 or len(holdout) <= embargo_bars + 60:
            fold_start = nominal_end
            fold_number += 1
            continue

        fold = {
            "fold": fold_number,
            "train_start_utc": training.open_time.iloc[0].isoformat(),
            "train_end_utc": training.open_time.iloc[-1].isoformat(),
            "test_boundary_utc": fold_start.isoformat(),
            "test_end_utc": holdout.open_time.iloc[-1].isoformat(),
            "test_coverage_pct": round(100 * coverage, 1),
            "training_candles": len(training),
            "test_candles_before_embargo": len(holdout),
        }
        for partition, data, evaluation_start in (
            ("training", training, 60),
            ("test", holdout, embargo_bars),
        ):
            for cost in COST_SCENARIOS_BPS:
                summary, _ = run_backtest(
                    data, coin, timeframe, round_trip_cost_bps=cost,
                    evaluation_start_index=evaluation_start,
                )
                fold[f"{partition}_{cost}bps"] = {
                    "trades": summary["trades"],
                    "expectancy_r": summary["expectancy_r_net"],
                    "win_rate_pct": summary["win_rate_pct"],
                    "profit_factor": summary["profit_factor_net"],
                    "max_drawdown_pct": summary["risk_sized_max_drawdown_pct_trade_sequence"],
                }
        rows.append(fold)
        fold_start = nominal_end
        fold_number += 1

    return {
        "instrument": coin,
        "timeframe": timeframe,
        "source_csv": str(csv_path),
        "method": "fixed strategy; rolling 365-day train, non-overlapping quarterly test, max-holding-window embargo",
        "train_days": train_days,
        "test_months": hold_months,
        "embargo_bars": embargo_bars,
        "cost_scenarios_bps": COST_SCENARIOS_BPS,
        "entry_or_exit_parameters_tuned": False,
        "folds": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", help="OHLCV CSV for one instrument and timeframe")
    parser.add_argument("--coin", choices=("ZEC", "GOLD"), required=True)
    parser.add_argument("--timeframe", choices=("1h",), default="1h",
                        help="Current study is limited to 1h for a consistent comparison")
    parser.add_argument("--train-days", type=int, default=365)
    parser.add_argument("--test-months", type=int, default=3)
    parser.add_argument("--embargo-bars", type=int, default=96)
    parser.add_argument("--output-dir", default="backtest-results/walk-forward")
    args = parser.parse_args()
    if args.train_days < 120 or args.test_months < 1 or args.embargo_bars < 0:
        parser.error("train-days must be >=120, test-months >=1, and embargo-bars >=0")

    result = walk_forward(args.csv, args.coin, args.timeframe,
                          args.train_days, args.test_months, args.embargo_bars)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{args.coin.lower()}-{args.timeframe}"
    json_path, csv_path = output_dir / f"{stem}.json", output_dir / f"{stem}.csv"
    json_path.write_text(json.dumps(result, indent=2) + "\n")
    flat_rows = []
    for fold in result["folds"]:
        for partition in ("training", "test"):
            for cost in COST_SCENARIOS_BPS:
                flat_rows.append({
                    "fold": fold["fold"], "partition": partition,
                    "train_start_utc": fold["train_start_utc"],
                    "train_end_utc": fold["train_end_utc"],
                    "test_boundary_utc": fold["test_boundary_utc"],
                    "test_end_utc": fold["test_end_utc"],
                    "cost_bps": cost,
                    **fold[f"{partition}_{cost}bps"],
                })
    with csv_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(flat_rows[0]) if flat_rows else ["fold"])
        writer.writeheader()
        writer.writerows(flat_rows)

    print(f"Saved {len(result['folds'])} walk-forward folds to {json_path} and {csv_path}")
    for fold in result["folds"]:
        train = fold["training_5bps"]
        test = fold["test_5bps"]
        print(f"fold {fold['fold']} test {fold['test_boundary_utc'][:10]}–{fold['test_end_utc'][:10]}: "
              f"train {train['trades']} trades, {train['expectancy_r']:+.3f}R; "
              f"test {test['trades']} trades, {test['expectancy_r']:+.3f}R")


if __name__ == "__main__":
    main()
