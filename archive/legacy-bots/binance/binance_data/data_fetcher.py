import time
import requests
import pandas as pd
from .config import BASE_URL, KLINE_LIMIT


# Binance interval mapping
BINANCE_INTERVAL_MAP = {
    "1m": "1m",
    "5m": "5m",
    "15m": "15m",
    "30m": "30m",
    "1h": "1h",
    "4h": "4h",
    "1d": "1d",
}


def fetch_klines(symbol, interval, limit=KLINE_LIMIT):
    """Fetch OHLCV kline data from Binance public API.

    Binance uses GET requests with query params.
    Response is an array of arrays:
    [openTime, open, high, low, close, volume, closeTime, ...]

    Args:
        symbol: Coin name (e.g. "BTC") — bare, no pair suffix.
                Automatically appends "USDT" for Binance.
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

    # Retry with backoff for transient errors (429, 5xx, network)
    data = None
    for attempt in range(3):
        try:
            resp = requests.get(f"{BASE_URL}/klines", params=params, timeout=10)
            if resp.status_code == 429:
                wait = 2 ** attempt
                time.sleep(wait)
                continue
            resp.raise_for_status()
            data = resp.json()
            break
        except (requests.ConnectionError, requests.Timeout) as e:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
    if data is None:
        return pd.DataFrame(columns=[
            "open_time", "open", "high", "low", "close", "volume", "close_time",
        ])

    if not data:
        return pd.DataFrame(columns=[
            "open_time", "open", "high", "low", "close", "volume", "close_time",
        ])

    # Binance returns arrays:
    # [openTime, open, high, low, close, volume, closeTime,
    #  quoteVolume, trades, takerBuyBase, takerBuyQuote, ignore]
    df = pd.DataFrame(data, columns=[
        "open_time", "open", "high", "low", "close", "volume",
        "close_time", "quote_volume", "trades", "taker_buy_base",
        "taker_buy_quote", "ignore",
    ])

    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = df[col].astype(float)

    df["open_time"] = pd.to_datetime(df["open_time"], unit="ms")
    df["close_time"] = pd.to_datetime(df["close_time"], unit="ms")

    # Keep only standard columns
    df = df[["open_time", "open", "high", "low", "close", "volume", "close_time"]]

    if len(df) > limit:
        df = df.tail(limit).reset_index(drop=True)

    return df


def _interval_to_ms(interval):
    """Convert interval string to milliseconds."""
    units = {"m": 60_000, "h": 3_600_000, "d": 86_400_000}
    num = int(interval[:-1])
    unit = interval[-1]
    return num * units[unit]
