#!/usr/bin/env python3
"""Multi-Regime Adaptive Trading Strategy - Live Signals (Hyperliquid)."""

import argparse
import sys
from adaptive_strategy.config import TIMEFRAMES, KLINE_LIMIT
from binance_data.data_fetcher import fetch_klines
from adaptive_strategy.indicators import add_all_indicators
from adaptive_strategy.signals import evaluate_signals, scan_historical_signals
from adaptive_strategy.display import (
    display_adaptive_signals, display_regime_details,
    display_historical_signals,
)


def main():
    parser = argparse.ArgumentParser(
        description="Multi-Regime Adaptive Trading Strategy (Hyperliquid)")
    parser.add_argument("coin", nargs="?", default="ZEC",
                        help="Coin symbol (default: ZEC)")
    args = parser.parse_args()
    symbol = args.coin.upper()

    results = {}
    all_historical = []

    for tf in TIMEFRAMES:
        try:
            df = fetch_klines(symbol, tf, limit=KLINE_LIMIT)
            df = add_all_indicators(df)
            result = evaluate_signals(df)
            results[tf] = result
            all_historical.extend(scan_historical_signals(df, tf))
        except Exception as e:
            print(f"  Error on {tf}: {e}", file=sys.stderr)
            results[tf] = {
                "signal": "NEUTRAL",
                "strength": 0,
                "regime": "RANGING",
                "adx": None,
                "close": None,
                "stop_loss": None,
                "indicators": {},
                "reason": f"Error: {e}",
            }

    display_adaptive_signals(results, symbol)
    display_regime_details(results, symbol)

    all_historical.sort(key=lambda s: s["time"], reverse=True)
    display_historical_signals(all_historical, symbol)


if __name__ == "__main__":
    main()
