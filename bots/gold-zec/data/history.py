#!/usr/bin/env python3
"""Download historical OHLCV CSV for strategy research.

ZEC history comes from Binance USDⓈ-M Futures ZECUSDT klines. Gold history
comes from Yahoo Finance GC=F and remains a COMEX continuous-futures proxy.
"""

import argparse
import time
from datetime import datetime, timezone

import pandas as pd
import requests
try:
    from .resample import resample_complete_4h
except ImportError:  # Running as `python data/history.py` from the bot directory.
    from resample import resample_complete_4h


ZEC_INTERVALS = {"5m": 300_000, "15m": 900_000, "1h": 3_600_000, "4h": 14_400_000}
GOLD_INTERVALS = {"5m": ("5m", "60d"), "15m": ("15m", "60d"), "1h": ("1h", "730d"), "4h": ("1h", "730d"), "1d": ("1d", "5y")}


def parse_utc(value):
    ts = pd.Timestamp(value)
    return ts.tz_localize("UTC") if ts.tzinfo is None else ts.tz_convert("UTC")


def fetch_zec(interval, start, end):
    duration = ZEC_INTERVALS[interval]
    start_ms = int(start.timestamp() * 1000)
    end_ms = int(end.timestamp() * 1000)
    rows = []
    page_count = 0
    url = "https://fapi.binance.com/fapi/v1/klines"
    while start_ms < end_ms:
        response = requests.get(url, params={
            "symbol": "ZECUSDT", "interval": interval,
            "startTime": start_ms, "endTime": end_ms, "limit": 1000,
        }, timeout=20)
        response.raise_for_status()
        page = response.json()
        if not page:
            break
        rows.extend(page)
        page_count += 1
        if page_count % 10 == 0:
            print(f"Downloaded {len(rows):,} {interval} ZEC candles so far…", flush=True)
        next_start = int(page[-1][0]) + duration
        if next_start <= start_ms:
            raise RuntimeError("Binance history pagination stopped advancing")
        start_ms = next_start
        if len(page) < 1000:
            break
        time.sleep(0.15)
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    data = pd.DataFrame(rows, columns=[
        "open_ms", "open", "high", "low", "close", "volume", "close_ms",
        "quote_volume", "trades", "taker_buy_base", "taker_buy_quote", "ignore",
    ])
    if data.empty:
        return pd.DataFrame(columns=["open_time", "open", "high", "low", "close", "volume", "close_time"])
    data = data[(data["close_ms"].astype("int64") < now_ms) & (data["open_ms"].astype("int64") < end_ms)]
    data["open_time"] = pd.to_datetime(data["open_ms"], unit="ms", utc=True)
    data["close_time"] = pd.to_datetime(data["close_ms"], unit="ms", utc=True)
    for column in ("open", "high", "low", "close", "volume"):
        data[column] = data[column].astype(float)
    return data[["open_time", "open", "high", "low", "close", "volume", "close_time"]].reset_index(drop=True)


def fetch_gold(interval, start, end):
    import yfinance as yf

    yahoo_interval, max_period = GOLD_INTERVALS[interval]
    now = pd.Timestamp.now(tz="UTC")
    # Yahoo limits intraday history. Clamp visibly to the supported window.
    max_days = int(max_period[:-1]) * (365 if max_period.endswith("y") else 1)
    if yahoo_interval == "1h":
        # Leave a small margin because Yahoo rejects requests at the exact
        # rolling 730-day edge after its epoch-second rounding.
        max_days -= 3
    earliest = now - pd.Timedelta(days=max_days)
    actual_start = max(start, earliest) if yahoo_interval != "1d" else start
    history = yf.Ticker("GC=F").history(
        start=actual_start.to_pydatetime(), end=end.to_pydatetime(),
        interval=yahoo_interval, auto_adjust=False,
    )
    if history.empty:
        return pd.DataFrame(columns=["open_time", "open", "high", "low", "close", "volume", "close_time"])
    if history.index.tz is None:
        history.index = history.index.tz_localize("UTC")
    else:
        history.index = history.index.tz_convert("UTC")
    if interval == "4h":
        history = resample_complete_4h(history)
    minutes = {"5m": 5, "15m": 15, "1h": 60, "4h": 240, "1d": 1440}[interval]
    data = pd.DataFrame({
        "open_time": pd.to_datetime(history.index, utc=True),
        "open": history["Open"].to_numpy(dtype=float),
        "high": history["High"].to_numpy(dtype=float),
        "low": history["Low"].to_numpy(dtype=float),
        "close": history["Close"].to_numpy(dtype=float),
        "volume": history["Volume"].fillna(0).to_numpy(dtype=float),
    })
    data["close_time"] = data["open_time"] + pd.Timedelta(minutes=minutes)
    data = data[data["close_time"] <= now]
    data = data[data["open_time"] >= actual_start]
    return data.reset_index(drop=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--coin", choices=("ZEC", "GOLD"), required=True)
    parser.add_argument("--timeframe", choices=("5m", "15m", "1h", "4h", "1d"), required=True)
    parser.add_argument("--start", required=True, help="Start time, ISO 8601; UTC is assumed if no offset is given")
    parser.add_argument("--end", default="now", help="End time, ISO 8601 or 'now'")
    parser.add_argument("--output", required=True, help="Output CSV path")
    args = parser.parse_args()
    start = parse_utc(args.start)
    end = pd.Timestamp.now(tz="UTC") if args.end == "now" else parse_utc(args.end)
    if start >= end:
        parser.error("--start must be before --end")
    if args.coin == "ZEC":
        if args.timeframe not in ZEC_INTERVALS:
            parser.error("ZEC supports 5m, 15m, 1h, and 4h")
        data = fetch_zec(args.timeframe, start, end)
    else:
        data = fetch_gold(args.timeframe, start, end)
        if args.timeframe in ("5m", "15m", "1h", "4h") and not data.empty and data.iloc[0]["open_time"] > start:
            print(f"Yahoo Finance intraday history is limited; the returned data starts at {data.iloc[0]['open_time'].isoformat()}.")
    if data.empty:
        raise SystemExit("No completed candles were returned for this date range.")
    output = pd.io.common.stringify_path(args.output)
    from pathlib import Path
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    data.to_csv(output, index=False)
    print(f"Saved {len(data)} completed {args.coin} {args.timeframe} candles to {args.output}")
    print(f"UTC range: {data.iloc[0]['open_time']} to {data.iloc[-1]['close_time']}")
    if args.coin == "GOLD":
        print("Source: Yahoo Finance GC=F COMEX continuous-futures proxy; not a broker XAUUSD CFD.")


if __name__ == "__main__":
    main()
