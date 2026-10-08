import requests
import pandas as pd
from .config import BASE_URL, KLINE_LIMIT


# Hyperliquid interval mapping: API expects specific interval strings
HL_INTERVAL_MAP = {
    "1m": "1m",
    "5m": "5m",
    "15m": "15m",
    "30m": "30m",
    "1h": "1h",
    "4h": "4h",
    "1d": "1d",
}


def fetch_klines(symbol, interval, limit=KLINE_LIMIT):
    """Fetch OHLCV kline data from Hyperliquid public API.

    Hyperliquid uses POST requests with JSON body to /info endpoint.
    Response is an array of objects: {t, T, o, h, l, c, v, n, i, s}.

    Args:
        symbol: Coin name (e.g. "ZEC") — bare, no pair suffix.
        interval: Timeframe (e.g. "1h").
        limit: Max candles to fetch (up to 500).

    Returns:
        DataFrame with open_time, open, high, low, close, volume, close_time.
    """
    hl_interval = HL_INTERVAL_MAP.get(interval, interval)

    # Hyperliquid requires startTime; compute it from limit and interval
    now_ms = int(pd.Timestamp.now(tz="UTC").timestamp() * 1000)
    interval_ms = _interval_to_ms(hl_interval)
    start_ms = now_ms - (limit * interval_ms)

    payload = {
        "type": "candleSnapshot",
        "req": {
            "coin": symbol,
            "interval": hl_interval,
            "startTime": start_ms,
            "endTime": now_ms,
        },
    }

    resp = requests.post(BASE_URL, json=payload, timeout=10)
    resp.raise_for_status()
    data = resp.json()

    if not data:
        return pd.DataFrame(columns=[
            "open_time", "open", "high", "low", "close", "volume", "close_time",
        ])

    df = pd.DataFrame(data)

    # Map Hyperliquid fields to standard columns
    df = df.rename(columns={
        "t": "open_time",
        "T": "close_time",
        "o": "open",
        "h": "high",
        "l": "low",
        "c": "close",
        "v": "volume",
    })

    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = df[col].astype(float)

    df["open_time"] = pd.to_datetime(df["open_time"], unit="ms")
    df["close_time"] = pd.to_datetime(df["close_time"], unit="ms")

    # Keep only standard columns
    keep = ["open_time", "open", "high", "low", "close", "volume", "close_time"]
    extra = [c for c in df.columns if c not in keep]
    df = df.drop(columns=extra, errors="ignore")

    # Limit to requested number of candles
    if len(df) > limit:
        df = df.tail(limit).reset_index(drop=True)

    return df


def _interval_to_ms(interval):
    """Convert interval string to milliseconds."""
    units = {"m": 60_000, "h": 3_600_000, "d": 86_400_000}
    num = int(interval[:-1])
    unit = interval[-1]
    return num * units[unit]
