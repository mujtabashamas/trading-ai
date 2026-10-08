#!/usr/bin/env python3
"""Parameter optimizer — sweeps key strategy params per coin/timeframe."""

import argparse
import itertools
import sys
from datetime import datetime, timedelta, timezone

import adaptive_strategy.config as cfg
import adaptive_strategy.backtest as bt_mod
import adaptive_strategy.regime as regime_mod
from adaptive_strategy.backtest import fetch_historical_klines, BacktestEngine

# Parameters to sweep
PARAM_GRID = {
    "ATR_MULTIPLIER": [1.5, 2.0, 2.5, 3.0],
    "TAKE_PROFIT_RR_RATIO": [1.5, 2.0, 3.0],
    "ADX_THRESHOLD": [20, 25, 30, 35],
    "MIN_CONFIRMS": [1, 2, 3],
}


def patch_all_modules(atr_mult, tp_rr, adx_thresh):
    """Patch values in ALL modules that imported them (not just config)."""
    # Config module
    cfg.ATR_MULTIPLIER = atr_mult
    cfg.TAKE_PROFIT_RR_RATIO = tp_rr
    cfg.ADX_THRESHOLD = adx_thresh
    cfg.ADX_TRENDING_ENTER = adx_thresh + 5
    cfg.ADX_TRENDING_EXIT = adx_thresh - 5

    # backtest.py imported these via 'from .config import ...'
    bt_mod.ATR_MULTIPLIER = atr_mult
    bt_mod.TAKE_PROFIT_RR_RATIO = tp_rr

    # regime.py imported ADX_THRESHOLD
    regime_mod.ADX_THRESHOLD = adx_thresh
    regime_mod.ADX_TRENDING_ENTER = adx_thresh + 5
    regime_mod.ADX_TRENDING_EXIT = adx_thresh - 5


def run_single(df, timeframe, atr_mult, tp_rr, adx_thresh, min_confirms,
               adjacent_dfs=None, coin=None):
    """Run one backtest with patched parameters. Returns stats dict or None."""
    import pandas as pd

    patch_all_modules(atr_mult, tp_rr, adx_thresh)

    engine = BacktestEngine(
        df, initial_capital=10000,
        timeframe=timeframe, adjacent_dfs=adjacent_dfs,
        coin=coin,
    )
    # Override per-coin params with optimizer values
    engine._atr_mult = atr_mult
    engine._tp_rr = tp_rr
    engine._adx_thresh = adx_thresh
    engine._min_confirms = min_confirms

    # Monkey-patch _evaluate_candle to use min_confirms
    def patched_eval(row, regime):
        if engine.is_short_tf:
            if bt_mod.VOL_REQUIRE_TRENDING and regime != "TRENDING":
                return "NEUTRAL"
            return engine._evaluate_candle_short_tf(row)

        if regime == "TRENDING":
            ema_8 = row.get("ema_8")
            ema_21 = row.get("ema_21")
            ema_55 = row.get("ema_55")
            macd_hist = row.get("macd_hist")
            st_dir = row.get("supertrend_dir", 0)
            if any(pd.isna(v) for v in [ema_8, ema_21, ema_55, macd_hist]):
                return "NEUTRAL"
            if ema_8 > ema_21:
                n = sum([macd_hist > 0, row["close"] > ema_55, st_dir == 1])
                if n >= min_confirms:
                    return "LONG"
            elif ema_8 < ema_21:
                n = sum([macd_hist < 0, row["close"] < ema_55, st_dir == -1])
                if n >= min_confirms:
                    return "SHORT"
        else:
            rsi = row.get("rsi")
            bb_upper = row.get("bb_upper")
            bb_lower = row.get("bb_lower")
            if any(pd.isna(v) for v in [rsi, bb_upper, bb_lower]):
                return "NEUTRAL"
            if row["close"] <= bb_lower and rsi < cfg.RSI_OVERSOLD:
                return "LONG"
            elif row["close"] >= bb_upper and rsi > cfg.RSI_OVERBOUGHT:
                return "SHORT"
        return "NEUTRAL"

    engine._evaluate_candle = patched_eval

    try:
        result = engine.run()
        return result["stats"]
    except Exception as e:
        print(f"  Error: {e}", file=sys.stderr)
        return None


def main():
    parser = argparse.ArgumentParser(description="Parameter optimizer")
    parser.add_argument("coin", nargs="?", default="BTC",
                        help="Coin symbol (default: BTC)")
    parser.add_argument("--timeframe", default="4h",
                        help="Timeframe (default: 4h)")
    parser.add_argument("--days", type=int, default=90,
                        help="Backtest days (default: 90)")
    parser.add_argument("--top", type=int, default=10,
                        help="Show top N results (default: 10)")
    args = parser.parse_args()
    symbol = args.coin.upper()

    end_time = datetime.now(timezone.utc)
    start_time = end_time - timedelta(days=args.days)

    print(f"\nFetching {args.days} days of {args.timeframe} data for {symbol}...")
    df = fetch_historical_klines(symbol, args.timeframe, start_time, end_time)
    if df.empty:
        print("No data fetched.", file=sys.stderr)
        sys.exit(1)
    print(f"Fetched {len(df)} candles.\n")

    # Fetch higher TF data if short TF
    adjacent_dfs = None
    if args.timeframe in cfg.SHORT_TIMEFRAMES:
        trend_tf = cfg.VOL_TREND_TF.get(args.timeframe)
        if trend_tf:
            print(f"Fetching {trend_tf} trend data...")
            trend_df = fetch_historical_klines(symbol, trend_tf, start_time, end_time)
            if not trend_df.empty:
                adjacent_dfs = {trend_tf: trend_df}

    combos = list(itertools.product(
        PARAM_GRID["ATR_MULTIPLIER"],
        PARAM_GRID["TAKE_PROFIT_RR_RATIO"],
        PARAM_GRID["ADX_THRESHOLD"],
        PARAM_GRID["MIN_CONFIRMS"],
    ))
    total = len(combos)
    print(f"Running {total} parameter combinations...\n")

    results = []
    for i, (atr_m, tp_rr, adx_t, min_c) in enumerate(combos):
        stats = run_single(df, args.timeframe, atr_m, tp_rr, adx_t, min_c,
                           adjacent_dfs, coin=symbol)
        if stats and stats["total_trades"] > 0:
            results.append({
                "atr_mult": atr_m,
                "tp_rr": tp_rr,
                "adx_thresh": adx_t,
                "min_confirms": min_c,
                **stats,
            })
        if (i + 1) % 20 == 0:
            print(f"  {i + 1}/{total} done...")

    if not results:
        print("No valid results.")
        return

    # Filter: require at least 5 trades
    viable = [r for r in results if r["total_trades"] >= 5]
    if not viable:
        viable = results

    # Sort: total_return_pct primary, profit_factor tiebreak, sharpe tiebreak
    viable.sort(key=lambda r: (
        r["total_return_pct"],
        r["profit_factor"],
        r["sharpe_ratio"],
    ), reverse=True)

    print(f"\n{'=' * 100}")
    print(f"  TOP {args.top} RESULTS for {symbol} ({args.timeframe}) — {args.days} days")
    print(f"{'=' * 100}")
    print(f"{'#':>3} | {'ATR_M':>5} | {'TP_RR':>5} | {'ADX':>4} | {'MinC':>4} | "
          f"{'Trades':>6} | {'WR%':>6} | {'PnL':>10} | {'Ret%':>7} | "
          f"{'PF':>5} | {'Sharpe':>7} | {'MaxDD%':>7}")
    print("-" * 100)

    for rank, r in enumerate(viable[:args.top], 1):
        pnl_str = f"${r['total_pnl']:+,.0f}"
        print(f"{rank:>3} | {r['atr_mult']:>5.1f} | {r['tp_rr']:>5.1f} | "
              f"{r['adx_thresh']:>4} | {r['min_confirms']:>4} | "
              f"{r['total_trades']:>6} | {r['win_rate']:>5.1f}% | "
              f"{pnl_str:>10} | {r['total_return_pct']:>+6.1f}% | "
              f"{r['profit_factor']:>5.2f} | {r['sharpe_ratio']:>7.2f} | "
              f"{r['max_drawdown_pct']:>6.1f}%")

    best = viable[0]
    print(f"\n{'=' * 100}")
    print(f"  BEST CONFIG for {symbol} ({args.timeframe}):")
    print(f"    ATR_MULTIPLIER = {best['atr_mult']}")
    print(f"    TAKE_PROFIT_RR_RATIO = {best['tp_rr']}")
    print(f"    ADX_THRESHOLD = {best['adx_thresh']}")
    print(f"    MIN_CONFIRMS = {best['min_confirms']}")
    print(f"    → {best['total_trades']} trades, WR {best['win_rate']:.1f}%, "
          f"PnL ${best['total_pnl']:+,.0f} ({best['total_return_pct']:+.1f}%), "
          f"PF {best['profit_factor']:.2f}, Sharpe {best['sharpe_ratio']:.2f}, "
          f"MaxDD {best['max_drawdown_pct']:.1f}%")


if __name__ == "__main__":
    main()
