#!/usr/bin/env python3
"""ZEC Data Collector — continuous volatility data logger.

Runs 24/7, fetches ZEC on key timeframes, logs ALL indicator data to CSV
every scan regardless of signal state. Used for volatility study and
strategy tuning.

Usage:
    python3 collector.py
    python3 collector.py --coin ZEC --log-dir logs
"""

import argparse
import csv
import math
import os
import signal
import sys
import time
from datetime import datetime, timezone

from adaptive_strategy.config import KLINE_LIMIT
from adaptive_strategy.indicators import add_all_indicators
from adaptive_strategy.signals import evaluate_signals
from binance_data.data_fetcher import fetch_klines


# Timeframe -> scan interval in seconds
TIMEFRAME_SCHEDULE = {
    "1m": 60,     # every 1 min
    "5m": 60,     # every 1 min
    "15m": 300,   # every 5 min
    "1h": 300,    # every 5 min
}

CSV_FIELDS = [
    "timestamp", "timeframe",
    "open", "high", "low", "close", "volume",
    "candle_range", "candle_body", "candle_range_pct",
    "rsi", "adx", "di_plus", "di_minus",
    "atr", "atr_pct",
    "bb_upper", "bb_middle", "bb_lower", "bb_width_pct", "bb_position",
    "ema_8", "ema_21", "ema_55",
    "macd", "macd_signal", "macd_hist",
    "supertrend", "supertrend_dir",
    "volume_ratio",
    "regime", "signal", "strength",
]


def safe_float(val, decimals=6):
    """Convert to float, return empty string for NaN/None."""
    if val is None:
        return ""
    try:
        f = float(val)
        if math.isnan(f):
            return ""
        return round(f, decimals)
    except (TypeError, ValueError):
        return ""


def get_csv_path(log_dir, coin, tf):
    """Get CSV path for current day."""
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return os.path.join(log_dir, f"data_{coin}_{tf}_{date_str}.csv")


def collect_one(coin, tf, prev_regime, log_dir):
    """Fetch data for one timeframe and append to CSV.

    Returns the current regime string for hysteresis.
    """
    df = fetch_klines(coin, tf, limit=KLINE_LIMIT)
    if df.empty:
        print(f"  {tf}: no data")
        return prev_regime

    df = add_all_indicators(df)
    result = evaluate_signals(df, prev_regime=prev_regime, timeframe=tf, coin=coin)

    latest = df.iloc[-1]

    # Raw OHLCV
    c = float(latest["close"]) if latest["close"] == latest["close"] else 0
    h = float(latest["high"]) if latest["high"] == latest["high"] else 0
    l = float(latest["low"]) if latest["low"] == latest["low"] else 0
    o = float(latest["open"]) if latest["open"] == latest["open"] else 0

    # Extra volatility columns
    candle_range = h - l
    candle_body = abs(c - o)
    candle_range_pct = (candle_range / c * 100) if c else 0

    atr = safe_float(latest.get("atr"))
    atr_pct = ""
    if atr != "" and c:
        atr_pct = round(float(atr) / c * 100, 4)

    bb_upper = safe_float(latest.get("bb_upper"), 4)
    bb_middle = safe_float(latest.get("bb_middle"), 4)
    bb_lower = safe_float(latest.get("bb_lower"), 4)

    bb_width_pct = ""
    bb_position = ""
    if all(v != "" for v in [bb_upper, bb_middle, bb_lower]):
        bbu = float(bb_upper)
        bbm = float(bb_middle)
        bbl = float(bb_lower)
        if bbm:
            bb_width_pct = round((bbu - bbl) / bbm * 100, 4)
        if bbu != bbl:
            bb_position = round((c - bbl) / (bbu - bbl), 4)

    row = {
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        "timeframe": tf,
        "open": safe_float(latest["open"], 4),
        "high": safe_float(latest["high"], 4),
        "low": safe_float(latest["low"], 4),
        "close": safe_float(latest["close"], 4),
        "volume": safe_float(latest["volume"], 2),
        "candle_range": round(candle_range, 4),
        "candle_body": round(candle_body, 4),
        "candle_range_pct": round(candle_range_pct, 4),
        "rsi": safe_float(latest.get("rsi"), 2),
        "adx": safe_float(latest.get("adx"), 2),
        "di_plus": safe_float(latest.get("di_plus"), 2),
        "di_minus": safe_float(latest.get("di_minus"), 2),
        "atr": atr,
        "atr_pct": atr_pct,
        "bb_upper": bb_upper,
        "bb_middle": bb_middle,
        "bb_lower": bb_lower,
        "bb_width_pct": bb_width_pct,
        "bb_position": bb_position,
        "ema_8": safe_float(latest.get("ema_8"), 4),
        "ema_21": safe_float(latest.get("ema_21"), 4),
        "ema_55": safe_float(latest.get("ema_55"), 4),
        "macd": safe_float(latest.get("macd"), 6),
        "macd_signal": safe_float(latest.get("macd_signal"), 6),
        "macd_hist": safe_float(latest.get("macd_hist"), 6),
        "supertrend": safe_float(latest.get("supertrend"), 4),
        "supertrend_dir": int(latest.get("supertrend_dir", 0)),
        "volume_ratio": safe_float(latest.get("volume_ratio"), 4),
        "regime": result["regime"],
        "signal": result["signal"],
        "strength": result["strength"],
    }

    csv_path = get_csv_path(log_dir, coin, tf)
    write_header = not os.path.exists(csv_path)

    with open(csv_path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        if write_header:
            writer.writeheader()
        writer.writerow(row)

    atr_str = f" atr%={atr_pct}" if atr_pct != "" else ""
    print(f"  {tf}: {result['signal']:>7} str={result['strength']:<3d} "
          f"[{result['regime']}] close={c:.2f}{atr_str}")

    return result["regime"]


def main():
    parser = argparse.ArgumentParser(description="ZEC Data Collector")
    parser.add_argument("--coin", default="ZEC", help="Coin to collect (default: ZEC)")
    parser.add_argument("--log-dir", default="logs", help="Log directory (default: logs)")
    args = parser.parse_args()

    coin = args.coin.upper()
    log_dir = args.log_dir
    os.makedirs(log_dir, exist_ok=True)

    print(f"\n=== Data Collector ===")
    print(f"  Coin: {coin}")
    print(f"  Timeframes: {', '.join(TIMEFRAME_SCHEDULE.keys())}")
    print(f"  Log dir: {log_dir}")
    print(f"  Started: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print(f"  Press Ctrl+C to stop\n")

    shutdown = False

    def handle_signal(sig, frame):
        nonlocal shutdown
        shutdown = True
        print("\nShutting down...")

    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)

    # Track last scan time per TF and prev regime per TF
    last_scan = {tf: 0 for tf in TIMEFRAME_SCHEDULE}
    prev_regimes = {tf: None for tf in TIMEFRAME_SCHEDULE}
    cycle = 0

    while not shutdown:
        now = time.time()
        scanned_any = False

        for tf, interval in TIMEFRAME_SCHEDULE.items():
            if now - last_scan[tf] >= interval:
                if not scanned_any:
                    cycle += 1
                    ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
                    print(f"\n--- scan #{cycle} at {ts} UTC ---")
                    scanned_any = True

                try:
                    prev_regimes[tf] = collect_one(
                        coin, tf, prev_regimes[tf], log_dir)
                    last_scan[tf] = now
                except Exception as e:
                    print(f"  ERROR {tf}: {e}", file=sys.stderr)
                    last_scan[tf] = now  # don't spam on persistent errors

        # Sleep 1s for responsive shutdown
        if not shutdown:
            try:
                time.sleep(1)
            except KeyboardInterrupt:
                shutdown = True
                print("\nShutting down...")

    print("Collector stopped.")


if __name__ == "__main__":
    main()
