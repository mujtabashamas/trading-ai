#!/usr/bin/env python3
"""Short TF parameter optimizer — sweeps volatility window params for 5m/15m."""

import argparse
import itertools
import sys
from datetime import datetime, timedelta, timezone

import adaptive_strategy.config as cfg
import adaptive_strategy.backtest as bt_mod
from adaptive_strategy.backtest import fetch_historical_klines, BacktestEngine
from adaptive_strategy.config import SHORT_TIMEFRAMES, VOL_TREND_TF

# Parameters to sweep for short TF volatility window
PARAM_GRID = {
    "VOL_ATR_RATIO_MIN": [1.2, 1.4, 1.6, 1.8, 2.0],
    "VOL_VOLUME_RATIO_MIN": [1.0, 1.2, 1.5],
    "VOL_CANDLE_BODY_MIN": [0.2, 0.4, 0.6],
    "VOL_ATR_MULTIPLIER": [1.0, 1.5, 2.0],
    "VOL_TAKE_PROFIT_RR": [1.5, 2.0, 3.0],
    "VOL_COOLDOWN_CANDLES": [4, 8],
}


def patch_vol_params(atr_ratio, vol_ratio, body_min, atr_mult, tp_rr, cooldown):
    """Patch volatility window params in all modules."""
    for mod in [cfg, bt_mod]:
        mod.VOL_ATR_RATIO_MIN = atr_ratio
        mod.VOL_VOLUME_RATIO_MIN = vol_ratio
        mod.VOL_CANDLE_BODY_MIN = body_min
        mod.VOL_ATR_MULTIPLIER = atr_mult
        mod.VOL_TAKE_PROFIT_RR = tp_rr
        mod.VOL_COOLDOWN_CANDLES = cooldown


def run_single(df, timeframe, params, adjacent_dfs=None, coin=None):
    """Run one backtest with patched vol params."""
    atr_ratio, vol_ratio, body_min, atr_mult, tp_rr, cooldown = params
    patch_vol_params(atr_ratio, vol_ratio, body_min, atr_mult, tp_rr, cooldown)

    engine = BacktestEngine(
        df, initial_capital=10000,
        timeframe=timeframe, adjacent_dfs=adjacent_dfs,
        coin=coin,
    )

    try:
        result = engine.run()
        return result["stats"]
    except Exception as e:
        print(f"  Error: {e}", file=sys.stderr)
        return None


def main():
    parser = argparse.ArgumentParser(description="Short TF parameter optimizer")
    parser.add_argument("coin", nargs="?", default="ZEC",
                        help="Coin symbol (default: ZEC)")
    parser.add_argument("--timeframe", default="15m",
                        help="Short timeframe (default: 15m)")
    parser.add_argument("--days", type=int, default=90,
                        help="Backtest days (default: 90)")
    parser.add_argument("--top", type=int, default=15,
                        help="Show top N results (default: 15)")
    args = parser.parse_args()
    symbol = args.coin.upper()

    if args.timeframe not in SHORT_TIMEFRAMES:
        print(f"Error: {args.timeframe} is not a short TF ({SHORT_TIMEFRAMES})")
        sys.exit(1)

    end_time = datetime.now(timezone.utc)
    start_time = end_time - timedelta(days=args.days)

    print(f"\nFetching {args.days} days of {args.timeframe} data for {symbol}...")
    df = fetch_historical_klines(symbol, args.timeframe, start_time, end_time)
    if df.empty:
        print("No data fetched.", file=sys.stderr)
        sys.exit(1)
    print(f"Fetched {len(df)} candles.")

    # Fetch higher TF trend data
    adjacent_dfs = None
    trend_tf = VOL_TREND_TF.get(args.timeframe)
    if trend_tf:
        print(f"Fetching {trend_tf} trend data...")
        trend_df = fetch_historical_klines(symbol, trend_tf, start_time, end_time)
        if not trend_df.empty:
            adjacent_dfs = {trend_tf: trend_df}
            print(f"  {trend_tf}: {len(trend_df)} candles")

    combos = list(itertools.product(
        PARAM_GRID["VOL_ATR_RATIO_MIN"],
        PARAM_GRID["VOL_VOLUME_RATIO_MIN"],
        PARAM_GRID["VOL_CANDLE_BODY_MIN"],
        PARAM_GRID["VOL_ATR_MULTIPLIER"],
        PARAM_GRID["VOL_TAKE_PROFIT_RR"],
        PARAM_GRID["VOL_COOLDOWN_CANDLES"],
    ))
    total = len(combos)
    print(f"\nRunning {total} parameter combinations...\n")

    results = []
    for i, params in enumerate(combos):
        stats = run_single(df, args.timeframe, params, adjacent_dfs, coin=symbol)
        if stats and stats["total_trades"] > 0:
            results.append({
                "atr_ratio": params[0],
                "vol_ratio": params[1],
                "body_min": params[2],
                "atr_mult": params[3],
                "tp_rr": params[4],
                "cooldown": params[5],
                **stats,
            })
        if (i + 1) % 50 == 0:
            print(f"  {i + 1}/{total} done...")

    if not results:
        print("No valid results.")
        return

    # Filter: require at least 3 trades
    viable = [r for r in results if r["total_trades"] >= 3]
    if not viable:
        viable = results

    # Sort by total_return_pct, then sharpe, then profit_factor
    viable.sort(key=lambda r: (
        r["total_return_pct"],
        r["sharpe_ratio"],
        r["profit_factor"],
    ), reverse=True)

    print(f"\n{'=' * 130}")
    print(f"  TOP {args.top} RESULTS for {symbol} ({args.timeframe}) — {args.days} days")
    print(f"{'=' * 130}")
    print(f"{'#':>3} | {'ATR_R':>5} | {'VOL_R':>5} | {'BODY':>5} | {'ATR_M':>5} | {'TP_RR':>5} | {'CD':>3} | "
          f"{'Trades':>6} | {'WR%':>6} | {'PnL':>10} | {'Ret%':>7} | "
          f"{'PF':>5} | {'Sharpe':>7} | {'MaxDD%':>7}")
    print("-" * 130)

    for rank, r in enumerate(viable[:args.top], 1):
        pnl_str = f"${r['total_pnl']:+,.0f}"
        print(f"{rank:>3} | {r['atr_ratio']:>5.1f} | {r['vol_ratio']:>5.1f} | "
              f"{r['body_min']:>5.1f} | {r['atr_mult']:>5.1f} | {r['tp_rr']:>5.1f} | {r['cooldown']:>3} | "
              f"{r['total_trades']:>6} | {r['win_rate']:>5.1f}% | "
              f"{pnl_str:>10} | {r['total_return_pct']:>+6.1f}% | "
              f"{r['profit_factor']:>5.2f} | {r['sharpe_ratio']:>7.2f} | "
              f"{r['max_drawdown_pct']:>6.1f}%")

    best = viable[0]
    print(f"\n{'=' * 130}")
    print(f"  BEST CONFIG for {symbol} ({args.timeframe}):")
    print(f"    VOL_ATR_RATIO_MIN = {best['atr_ratio']}")
    print(f"    VOL_VOLUME_RATIO_MIN = {best['vol_ratio']}")
    print(f"    VOL_CANDLE_BODY_MIN = {best['body_min']}")
    print(f"    VOL_ATR_MULTIPLIER = {best['atr_mult']}")
    print(f"    VOL_TAKE_PROFIT_RR = {best['tp_rr']}")
    print(f"    VOL_COOLDOWN_CANDLES = {best['cooldown']}")
    print(f"    → {best['total_trades']} trades, WR {best['win_rate']:.1f}%, "
          f"PnL ${best['total_pnl']:+,.0f} ({best['total_return_pct']:+.1f}%), "
          f"PF {best['profit_factor']:.2f}, Sharpe {best['sharpe_ratio']:.2f}, "
          f"MaxDD {best['max_drawdown_pct']:.1f}%")


if __name__ == "__main__":
    main()
