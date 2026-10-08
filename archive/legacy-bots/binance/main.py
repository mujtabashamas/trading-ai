#!/usr/bin/env python3
"""Trading Signal Analyzer - Bollinger Bands + RSI Strategy (Hyperliquid)."""

import argparse
import sys
from binance_data.config import TIMEFRAMES
from binance_data.data_fetcher import fetch_klines
from binance_data.indicators import add_bollinger_bands, add_rsi
from binance_data.signals import evaluate_signals, scan_historical_signals
from binance_data.display import display_signals, display_historical_signals


def main():
    parser = argparse.ArgumentParser(
        description="BB+RSI Trading Signal Analyzer (Hyperliquid)")
    parser.add_argument("coin", nargs="?", default="ZEC",
                        help="Coin symbol (default: ZEC)")
    args = parser.parse_args()
    symbol = args.coin.upper()

    results = {}
    all_historical = []

    for tf in TIMEFRAMES:
        try:
            df = fetch_klines(symbol, tf)
            df = add_bollinger_bands(df)
            df = add_rsi(df)
            result = evaluate_signals(df)
            results[tf] = result
            all_historical.extend(scan_historical_signals(df, tf))
        except Exception as e:
            print(f"  Error on {tf}: {e}", file=sys.stderr)
            results[tf] = {
                "signal": "NEUTRAL",
                "strength": 0,
                "close": None,
                "rsi": None,
                "bb_upper": None,
                "bb_middle": None,
                "bb_lower": None,
                "reason": f"Error: {e}",
            }

    display_signals(results, symbol)

    # Sort historical signals by time descending (most recent first)
    all_historical.sort(key=lambda s: s["time"], reverse=True)
    display_historical_signals(all_historical, symbol)


if __name__ == "__main__":
    main()
