#!/usr/bin/env python3
"""Small, explicit OHLCV research backtester for one instrument/timeframe.

Input CSV must contain UTC-aware `open_time`, OHLCV columns, and must represent
one continuous product/timeframe. Costs are user-supplied round-trip bps and
position size risks a user-specified fraction of equity to the initial stop.
This tool does not infer broker costs or provide live-trading recommendations.
"""

import argparse
import json
from pathlib import Path

import pandas as pd

from strategy.indicators import add_all_indicators, add_all_emas
from strategy.signals import evaluate_signals


REQUIRED = {"open_time", "open", "high", "low", "close", "volume"}
INDICATOR_COLUMNS = {
    "atr", "adx", "ema_8", "ema_21", "ema_55", "macd_hist", "rsi",
    "supertrend_dir", "atr_ratio", "volume_ratio", "bb_upper", "bb_lower",
}


def load_candles(path):
    df = pd.read_csv(path)
    missing = REQUIRED - set(df.columns)
    if missing:
        raise ValueError(f"CSV missing required columns: {', '.join(sorted(missing))}")
    df["open_time"] = pd.to_datetime(df["open_time"], utc=True, errors="raise")
    if "close_time" in df.columns:
        df["close_time"] = pd.to_datetime(df["close_time"], utc=True, errors="raise")
    df = df.sort_values("open_time").drop_duplicates("open_time").reset_index(drop=True)
    if len(df) < 100:
        raise ValueError("Need at least 100 candles; strategy warm-up and evaluation need history")
    if (df[["open", "high", "low", "close"]] <= 0).any().any():
        raise ValueError("OHLC prices must be positive")
    if ((df["high"] < df[["open", "close", "low"]].max(axis=1)) |
            (df["low"] > df[["open", "close", "high"]].min(axis=1))).any():
        raise ValueError("Invalid OHLC range detected")
    return df


def run_backtest(df, coin, timeframe, round_trip_cost_bps=0.0, max_holding_bars=96,
                 higher_tf_df=None, evaluation_start_index=60, risk_per_trade_pct=1.0,
                 stop_scale=1.0, target_scale=1.0):
    """Signal on bar close; enter next bar open; conservative OHLC stop/target fills."""
    if round_trip_cost_bps < 0:
        raise ValueError("round-trip costs cannot be negative")
    if not 0 < risk_per_trade_pct <= 5:
        raise ValueError("risk per trade must be greater than 0% and no more than 5%")
    if stop_scale <= 0 or target_scale <= 0:
        raise ValueError("stop and target scales must be positive")
    higher_tf = {"5m": "1h", "15m": "4h"}.get(timeframe) if coin == "ZEC" else None
    if higher_tf and higher_tf_df is None:
        raise ValueError(f"ZEC {timeframe} backtests require --higher-tf-csv ({higher_tf} candles) to reproduce the live trend filter")
    data = df.copy() if INDICATOR_COLUMNS.issubset(df.columns) else add_all_indicators(df.copy())
    if higher_tf_df is not None:
        higher_columns = {"ema_8", "ema_21", "ema_55"}
        higher = higher_tf_df.copy() if higher_columns.issubset(higher_tf_df.columns) else add_all_emas(higher_tf_df.copy())
        if "close_time" not in higher:
            durations = {"1h": pd.Timedelta(hours=1), "4h": pd.Timedelta(hours=4)}
            higher["close_time"] = higher["open_time"] + durations[higher_tf]
        higher = higher.dropna(subset=["ema_8", "ema_21", "ema_55"]).sort_values("close_time")
        higher_close_times = pd.DatetimeIndex(higher["close_time"])
    else:
        higher_close_times = None
    trades = []
    i = max(60, evaluation_start_index)
    while i < len(data) - 1:
        # Indicators were calculated causally across the history above. The
        # strategy only reads recent rows, so passing a short suffix avoids an
        # O(n²) prefix copy on long 5m datasets without changing its inputs.
        signal = evaluate_signals(data.iloc[max(0, i - 60):i + 1], timeframe=timeframe, coin=coin)
        side = signal["signal"]
        if side != "NEUTRAL" and higher_tf:
            decision_time = data.iloc[i]["open_time"] + pd.Timedelta({"5m": 5, "15m": 15}[timeframe], unit="minutes")
            higher_index = higher_close_times.searchsorted(decision_time, side="right") - 1
            if higher_index < 0:
                side = "NEUTRAL"
            else:
                trend = higher.iloc[higher_index]
                bullish = trend["ema_8"] > trend["ema_21"] > trend["ema_55"]
                bearish = trend["ema_8"] < trend["ema_21"] < trend["ema_55"]
                if (side == "LONG" and bearish) or (side == "SHORT" and bullish):
                    side = "NEUTRAL"
        if side == "NEUTRAL" or signal.get("stop_loss") is None or signal.get("take_profit") is None:
            i += 1
            continue

        entry_i = i + 1
        entry = float(data.iloc[entry_i]["open"])
        direction = 1 if side == "LONG" else -1
        signal_close = float(signal["close"])
        stop_distance = abs(signal_close - float(signal["stop_loss"])) * stop_scale
        target_distance = abs(float(signal["take_profit"]) - signal_close) * target_scale
        stop = signal_close - direction * stop_distance
        target = signal_close + direction * target_distance
        risk = abs(entry - stop)
        if risk <= 0:
            i += 1
            continue

        exit_i = min(entry_i + max_holding_bars, len(data) - 1)
        exit_price, exit_reason, actual_exit_i = float(data.iloc[exit_i]["close"]), "TIME_LIMIT", exit_i
        for j in range(entry_i, exit_i + 1):
            bar = data.iloc[j]
            o, h, l = float(bar["open"]), float(bar["high"]), float(bar["low"])
            if direction == 1:
                # If both barriers are crossed in one OHLC bar, assume the stop
                # was hit first. Gaps fill at the open when worse than the level.
                if o <= stop:
                    exit_price, exit_reason, actual_exit_i = o, "STOP_GAP", j
                    break
                if o >= target:
                    exit_price, exit_reason, actual_exit_i = o, "TARGET_GAP", j
                    break
                if l <= stop and h >= target:
                    exit_price, exit_reason, actual_exit_i = stop, "STOP_AMBIGUOUS_BAR", j
                    break
                if l <= stop:
                    exit_price, exit_reason, actual_exit_i = stop, "STOP", j
                    break
                if h >= target:
                    exit_price, exit_reason, actual_exit_i = target, "TARGET", j
                    break
            else:
                if o >= stop:
                    exit_price, exit_reason, actual_exit_i = o, "STOP_GAP", j
                    break
                if o <= target:
                    exit_price, exit_reason, actual_exit_i = o, "TARGET_GAP", j
                    break
                if h >= stop and l <= target:
                    exit_price, exit_reason, actual_exit_i = stop, "STOP_AMBIGUOUS_BAR", j
                    break
                if h >= stop:
                    exit_price, exit_reason, actual_exit_i = stop, "STOP", j
                    break
                if l <= target:
                    exit_price, exit_reason, actual_exit_i = target, "TARGET", j
                    break

        gross_return = direction * (exit_price - entry) / entry
        net_return = gross_return - round_trip_cost_bps / 10_000
        risk_fraction = risk / entry
        trades.append({
            "side": side,
            "signal_time": data.iloc[i]["open_time"].isoformat(),
            "entry_time": data.iloc[entry_i]["open_time"].isoformat(),
            "exit_time": data.iloc[actual_exit_i]["open_time"].isoformat(),
            "entry": entry,
            "exit": exit_price,
            "stop": stop,
            "target": target,
            "exit_reason": exit_reason,
            "gross_return_pct": gross_return * 100,
            "net_return_pct": net_return * 100,
            "r_multiple_gross": direction * (exit_price - entry) / risk,
            "r_multiple_net": net_return / risk_fraction,
            "regime": signal.get("regime", "UNKNOWN"),
            "strategy_id": signal["strategy_id"],
        })
        i = actual_exit_i + 1

    returns = pd.Series([t["net_return_pct"] / 100 for t in trades], dtype=float)
    # Size every trade so the entry-to-stop risk is the chosen share of equity;
    # price gaps can still lose more than planned. This avoids pretending that
    # the whole account is the position notional on every trade.
    risk_returns = pd.Series([t["r_multiple_net"] * risk_per_trade_pct / 100 for t in trades], dtype=float)
    equity = (1 + risk_returns).cumprod() if not risk_returns.empty else risk_returns
    peak = equity.cummax() if not equity.empty else equity
    drawdown = equity / peak - 1 if not equity.empty else equity
    winners = returns[returns > 0]
    losers = returns[returns < 0]
    winning_sum, losing_sum = float(winners.sum()), abs(float(losers.sum()))
    by_regime = {}
    for regime in sorted({trade["regime"] for trade in trades}):
        regime_returns = [trade["net_return_pct"] / 100 for trade in trades if trade["regime"] == regime]
        by_regime[regime] = {
            "trades": len(regime_returns),
            "win_rate_pct": round(100 * sum(value > 0 for value in regime_returns) / len(regime_returns), 2),
            "mean_net_return_pct": round(100 * sum(regime_returns) / len(regime_returns), 4),
        }
    by_year = {}
    for year in sorted({trade["entry_time"][:4] for trade in trades}):
        year_trades = [trade for trade in trades if trade["entry_time"][:4] == year]
        year_r = [trade["r_multiple_net"] for trade in year_trades]
        year_returns = [trade["net_return_pct"] / 100 for trade in year_trades]
        year_wins = sum(value > 0 for value in year_returns)
        by_year[year] = {
            "trades": len(year_trades),
            "win_rate_pct": round(100 * year_wins / len(year_trades), 2),
            "expectancy_r_net": round(sum(year_r) / len(year_r), 3),
            "profit_factor_net": round(
                sum(value for value in year_returns if value > 0) /
                abs(sum(value for value in year_returns if value < 0)), 3
            ) if any(value < 0 for value in year_returns) else None,
        }
    summary = {
        "instrument": coin,
        "timeframe": timeframe,
        "candles_in_dataset": len(df),
        "candles_in_evaluation": len(df) - min(evaluation_start_index, len(df)),
        "start_utc": df.iloc[min(evaluation_start_index, len(df) - 1)]["open_time"].isoformat(),
        "end_utc": df.iloc[-1]["open_time"].isoformat(),
        "round_trip_cost_bps": round_trip_cost_bps,
        "stop_scale": stop_scale,
        "target_scale": target_scale,
        "risk_per_trade_pct": risk_per_trade_pct,
        "trades": len(trades),
        "win_rate_pct": round(100 * len(winners) / len(trades), 2) if trades else 0,
        "profit_factor_net": round(winning_sum / losing_sum, 3) if losing_sum > 0 else None,
        "risk_sized_net_return_pct_compounded": round(100 * ((equity.iloc[-1] - 1) if not equity.empty else 0), 2),
        "risk_sized_max_drawdown_pct_trade_sequence": round(100 * drawdown.min(), 2) if not drawdown.empty else 0,
        "expectancy_r_gross": round(sum(t["r_multiple_gross"] for t in trades) / len(trades), 3) if trades else 0,
        "expectancy_r_net": round(sum(t["r_multiple_net"] for t in trades) / len(trades), 3) if trades else 0,
        "average_win_pct": round(100 * winners.mean(), 3) if not winners.empty else 0,
        "average_loss_pct": round(100 * losers.mean(), 3) if not losers.empty else 0,
        "exit_reasons": pd.Series([t["exit_reason"] for t in trades]).value_counts().to_dict(),
        "by_regime": by_regime,
        "by_year": by_year,
        "limitations": ["Research only", "Costs are a user-supplied flat round-trip estimate", "No spread, market impact, swaps/funding, or partial fills beyond that estimate", "No margin, liquidation, or broker contract-multiplier model", "Price gaps can lose more than the chosen risk fraction", "No chronological split is applied automatically; use --test-ratio"],
    }
    return summary, trades


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", help="OHLCV CSV for one instrument and timeframe")
    parser.add_argument("--coin", choices=("ZEC", "GOLD"), required=True)
    parser.add_argument("--timeframe", choices=("5m", "15m", "1h", "4h"), required=True)
    parser.add_argument("--round-trip-cost-bps", type=float, default=0.0,
                        help="Explicit total friction per completed trade in basis points; default 0 is optimistic")
    parser.add_argument("--risk-per-trade-pct", type=float, default=1.0,
                        help="Account equity fraction risked to the initial stop per trade (default 1; gaps can exceed it)")
    parser.add_argument("--max-holding-bars", type=int, default=96)
    parser.add_argument("--test-ratio", type=float, default=0.0,
                        help="Evaluate only the final chronological fraction (e.g. 0.3); earlier candles are used for indicator warm-up")
    parser.add_argument("--higher-tf-csv", help="Required for ZEC 5m/15m to reproduce its higher-timeframe EMA filter")
    parser.add_argument("--output", help="Optional trades CSV path")
    args = parser.parse_args()
    if args.max_holding_bars < 1:
        parser.error("--max-holding-bars must be at least 1")
    if not 0 <= args.test_ratio < 1:
        parser.error("--test-ratio must be at least 0 and less than 1")
    higher_df = load_candles(args.higher_tf_csv) if args.higher_tf_csv else None
    candles = load_candles(args.csv)
    split_index = int(len(candles) * (1 - args.test_ratio)) if args.test_ratio else 60
    # A training-position opened immediately before the split may remain open
    # for max_holding_bars. Leave that entire window unscored before starting
    # holdout entries so train and test positions cannot overlap.
    evaluation_start = max(60, split_index + args.max_holding_bars if args.test_ratio else 60)
    summary, trades = run_backtest(candles, args.coin, args.timeframe,
                                   args.round_trip_cost_bps, args.max_holding_bars, higher_df,
                                   evaluation_start, args.risk_per_trade_pct)
    summary["evaluation"] = (
        f"final {args.test_ratio:.0%} chronological holdout after {args.max_holding_bars}-bar embargo"
        if args.test_ratio else "full supplied history; no holdout"
    )
    summary["chronological_split_index"] = split_index if args.test_ratio else None
    summary["holdout_embargo_bars"] = args.max_holding_bars if args.test_ratio else 0
    summary["evaluation_start_index"] = evaluation_start
    print(json.dumps(summary, indent=2))
    if args.output:
        pd.DataFrame(trades).to_csv(Path(args.output), index=False)


if __name__ == "__main__":
    main()
