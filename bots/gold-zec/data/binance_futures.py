"""Fetch ZEC OHLCV data from Binance Futures API (ZECUSDT perpetual)."""

import time
import requests
import pandas as pd

BASE_URL = "https://fapi.binance.com/fapi/v1"

BINANCE_INTERVAL_MAP = {
    "5m": "5m",
    "15m": "15m",
    "1h": "1h",
    "4h": "4h",
}


def fetch_klines(symbol, interval, limit=200):
    """Fetch OHLCV kline data from Binance Futures API.

    Args:
        symbol: Coin name (e.g. "ZEC") — bare, no pair suffix.
                Automatically appends "USDT" for Binance Futures.
        interval: Timeframe (e.g. "1h").
        limit: Max candles to fetch (up to 1000).

    Returns:
        DataFrame with open_time, open, high, low, close, volume, close_time.
    """
    binance_interval = BINANCE_INTERVAL_MAP.get(interval, interval)
    binance_symbol = f"{symbol.upper()}USDT"

    params = {
        "symbol": binance_symbol,
        "interval": binance_interval,
        "limit": min(limit, 1000),
    }

    data = None
    for attempt in range(3):
        try:
            resp = requests.get(f"{BASE_URL}/klines", params=params, timeout=10)
            if resp.status_code == 429:
                time.sleep(2 ** attempt)
                continue
            resp.raise_for_status()
            data = resp.json()
            break
        except (requests.ConnectionError, requests.Timeout):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)

    if not data:
        return pd.DataFrame(columns=[
            "open_time", "open", "high", "low", "close", "volume", "close_time",
        ])

    # Binance includes the currently forming candle. Strategy decisions must
    # use closed bars only, otherwise live signals can repaint.
    now_ms = int(pd.Timestamp.now(tz="UTC").timestamp() * 1000)
    data = [row for row in data if int(row[6]) < now_ms]
    if not data:
        return pd.DataFrame(columns=[
            "open_time", "open", "high", "low", "close", "volume", "close_time",
        ])

    df = pd.DataFrame(data, columns=[
        "open_time", "open", "high", "low", "close", "volume",
        "close_time", "quote_volume", "trades", "taker_buy_base",
        "taker_buy_quote", "ignore",
    ])

    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = df[col].astype(float)

    df["open_time"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
    df["close_time"] = pd.to_datetime(df["close_time"], unit="ms", utc=True)

    df = df[["open_time", "open", "high", "low", "close", "volume", "close_time"]]

    if len(df) > limit:
        df = df.tail(limit).reset_index(drop=True)

    return df
