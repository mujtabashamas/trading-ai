#!/usr/bin/env python3
"""Gold + ZEC research signal scanner.

Scans Gold (via Yahoo GC=F proxy) and ZEC (via Binance Futures), with a
separate, explicitly unvalidated strategy hypothesis for each instrument.

Writes signals to existing MongoDB databases:
  - GOLD -> gold-gc-signals (Yahoo GC=F scanner records; distinct from flx:GOLD)
  - ZEC  -> binance-signals (ZEC Futures dashboard records)

Usage:
    python bot.py              # Scan all coins and timeframes
    python bot.py GOLD         # Scan only Gold
    python bot.py ZEC          # Scan only ZEC
    python bot.py --once       # Single scan, then exit
"""

import sys
import time
from datetime import datetime, timezone

from strategy.config import (
    TRADING_COINS, COIN_TIMEFRAMES, KLINE_LIMIT, TF_SCAN_INTERVALS,
)
from strategy.indicators import add_all_indicators
from strategy.signals import evaluate_signals, check_higher_tf_trend
from data.gold import fetch_klines as fetch_gold_klines
from data.binance_futures import fetch_klines as fetch_zec_klines
from db import insert_market_candles, insert_tracker_signal, ensure_indexes, is_connected


# Data fetcher per coin
FETCHERS = {
    "GOLD": fetch_gold_klines,
    "ZEC": fetch_zec_klines,
}

# Track last signal per (coin, tf) to detect changes
_last_signals = {}

# Track last scan time per (coin, tf)
_last_scan_times = {}


def fetch_klines(coin, timeframe, limit=KLINE_LIMIT):
    """Route to the correct data fetcher based on coin."""
    fetcher = FETCHERS.get(coin.upper())
    if fetcher is None:
        raise ValueError(f"No data fetcher for {coin}")
    return fetcher(coin, timeframe, limit=limit)


def scan_coin_tf(coin, timeframe):
    """Run a single scan for one coin+timeframe. Returns result dict or None."""
    try:
        df = fetch_klines(coin, timeframe)
        if df.empty or len(df) < 60:
            print(f"  [{coin} {timeframe}] Insufficient data ({len(df)} candles)")
            return None

        if coin.upper() == "GOLD":
            insert_market_candles(coin, timeframe, df)

        df = add_all_indicators(df)
        result = evaluate_signals(df, timeframe=timeframe, coin=coin)

        # Higher TF trend filter for short timeframes
        if coin.upper() == "ZEC" and timeframe in ("5m", "15m") and result["signal"] != "NEUTRAL":
            trend, trend_details = check_higher_tf_trend(
                coin, timeframe, fetch_fn=fetch_klines
            )
            if trend == "BULLISH" and result["signal"] == "SHORT":
                result["signal"] = "NEUTRAL"
                result["strength"] = 0
                result["reason"] += f" [BLOCKED: higher TF {trend_details.get('tf','')} bullish]"
            elif trend == "BEARISH" and result["signal"] == "LONG":
                result["signal"] = "NEUTRAL"
                result["strength"] = 0
                result["reason"] += f" [BLOCKED: higher TF {trend_details.get('tf','')} bearish]"

        return result

    except Exception as e:
        print(f"  [{coin} {timeframe}] Error: {e}")
        return None


def print_signal(coin, timeframe, result):
    """Pretty-print a signal result to console."""
    sig = result["signal"]
    strength = result.get("strength", 0)
    regime = result.get("regime", "?")
    close = result.get("close", 0)
    rsi = result.get("indicators", {}).get("rsi")
    adx = result.get("adx")

    # Color codes
    if sig == "LONG":
        icon = "\033[92m▲ LONG\033[0m"
    elif sig == "SHORT":
        icon = "\033[91m▼ SHORT\033[0m"
    else:
        icon = "\033[90m— NEUTRAL\033[0m"

    rsi_str = f"{rsi:.1f}" if rsi and not str(rsi) == "nan" else "—"
    adx_str = f"{adx:.1f}" if adx and not str(adx) == "nan" else "—"

    print(f"  {coin:>5} {timeframe:>3} │ {icon:>25} str={strength:>3} │ "
          f"regime={regime:<8} │ close={close:>10.2f} │ RSI={rsi_str:>5} ADX={adx_str:>5}")

    if sig != "NEUTRAL":
        sl = result.get("stop_loss")
        tp = result.get("take_profit")
        sl_str = f"{sl:.2f}" if sl else "—"
        tp_str = f"{tp:.2f}" if tp else "—"
        print(f"        │ SL={sl_str}  TP={tp_str}  │ {result.get('reason', '')}")


def run_scan(coins):
    """Run a full scan across all coins and timeframes."""
    now = datetime.now(timezone.utc)
    print(f"\n{'='*90}")
    print(f"  SCAN @ {now.strftime('%Y-%m-%d %H:%M:%S')} UTC")
    print(f"{'='*90}")

    for coin in coins:
        for tf in COIN_TIMEFRAMES.get(coin.upper(), []):
            # Respect scan intervals
            key = (coin, tf)
            interval_min = TF_SCAN_INTERVALS.get(tf, 5)
            last_scan = _last_scan_times.get(key)
            if last_scan:
                elapsed = (now - last_scan).total_seconds() / 60
                if elapsed < interval_min:
                    continue

            result = scan_coin_tf(coin, tf)
            if result is None:
                continue

            _last_scan_times[key] = now
            print_signal(coin, tf, result)

            # Detect signal change
            prev = _last_signals.get(key)
            current_sig = result["signal"]
            if prev != current_sig:
                if current_sig != "NEUTRAL":
                    print(f"        │ ★ SIGNAL CHANGE: {prev or 'NONE'} → {current_sig}")
                _last_signals[key] = current_sig

            # Store tracker signal in MongoDB
            insert_tracker_signal(coin, tf, result)

    print(f"{'─'*90}")


def main():
    # Parse args
    coins = TRADING_COINS
    once = False

    for arg in sys.argv[1:]:
        if arg == "--once":
            once = True
        elif arg.upper() in TRADING_COINS:
            coins = [arg.upper()]
        else:
            print(f"Unknown arg: {arg}")
            print("Usage: python bot.py [GOLD|ZEC] [--once]")
            sys.exit(1)

    print(f"Gold+ZEC research scanner (signals are unvalidated hypotheses)")
    print(f"  Coins: {', '.join(coins)}")
    for coin in coins:
        source = "Yahoo GC=F research proxy" if coin == "GOLD" else "Binance USDⓈ-M Futures ZECUSDT"
        print(f"  {coin} source: {source} | timeframes: {', '.join(COIN_TIMEFRAMES[coin])}")
    print(f"  Mode: {'single scan' if once else 'continuous (60s loop)'}")

    # Check MongoDB
    if is_connected():
        print("  MongoDB: connected")
        ensure_indexes()
    else:
        print("  MongoDB: NOT connected — signals will only print to console")

    if once:
        run_scan(coins)
        return

    # Continuous loop
    while True:
        try:
            run_scan(coins)
            time.sleep(60)
        except KeyboardInterrupt:
            print("\nStopped.")
            break
        except Exception as e:
            print(f"\n[ERROR] {e}")
            time.sleep(30)


if __name__ == "__main__":
    main()
