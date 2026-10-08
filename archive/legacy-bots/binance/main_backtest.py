#!/usr/bin/env python3
"""Backtest runner for the Multi-Regime Adaptive Strategy (Binance)."""

import argparse
import sys
from datetime import datetime, timedelta, timezone
import pandas as pd
from adaptive_strategy.backtest import fetch_historical_klines, BacktestEngine
from adaptive_strategy.config import SHORT_TIMEFRAMES, VOL_TREND_TF
from adaptive_strategy.display import display_backtest_results


def main():
    parser = argparse.ArgumentParser(
        description="Backtest the adaptive strategy (Hyperliquid)")
    parser.add_argument("coin", nargs="?", default="ZEC",
                        help="Coin symbol (default: ZEC)")
    parser.add_argument("--timeframe", default="1h",
                        help="Candle timeframe (default: 1h)")
    parser.add_argument("--days", type=int, default=90,
                        help="Number of days to backtest (default: 90)")
    parser.add_argument("--capital", type=float, default=10000,
                        help="Initial capital in USDT (default: 10000)")
    args = parser.parse_args()
    symbol = args.coin.upper()

    end_time = datetime.now(timezone.utc)
    start_time = end_time - timedelta(days=args.days)

    print(f"\nFetching {args.days} days of {args.timeframe} data for {symbol}...")
    df = fetch_historical_klines(
        symbol, args.timeframe,
        start_time=start_time, end_time=end_time,
    )

    if df.empty:
        print("No data fetched. Check your connection and try again.",
              file=sys.stderr)
        sys.exit(1)

    print(f"Fetched {len(df)} candles. Running backtest...")

    # Fetch higher TF trend data for volatility window confirmation
    adjacent_dfs = None
    if args.timeframe in SHORT_TIMEFRAMES:
        trend_tf = VOL_TREND_TF.get(args.timeframe)
        if trend_tf:
            print(f"Fetching {trend_tf} trend data for higher TF confirmation...")
            trend_df = fetch_historical_klines(
                symbol, trend_tf,
                start_time=start_time, end_time=end_time,
            )
            if not trend_df.empty:
                adjacent_dfs = {trend_tf: trend_df}
                print(f"  {trend_tf}: {len(trend_df)} candles")

    engine = BacktestEngine(
        df, initial_capital=args.capital,
        timeframe=args.timeframe, adjacent_dfs=adjacent_dfs,
        coin=symbol,
    )
    result = engine.run()

    display_backtest_results(result, symbol, args.timeframe)


if __name__ == "__main__":
    main()
