"""Fetch Gold OHLCV data via YFinance (GC=F — Gold Futures).

Works regardless of broker (OctaFX, etc.) — YFinance provides free
market data for gold futures from CME.
"""

import pandas as pd
import yfinance as yf
from datetime import timedelta
from .resample import resample_complete_4h


INTERVAL_DURATION = {
    "5m": timedelta(minutes=5),
    "15m": timedelta(minutes=15),
    "1h": timedelta(hours=1),
    "4h": timedelta(hours=4),
}

# YFinance interval mapping
YF_INTERVAL_MAP = {
    "5m": "5m",
    "15m": "15m",
    "1h": "1h",
    "4h": "1h",   # YFinance doesn't support 4h — we fetch 1h and resample
}

# Period needed per interval to get ~200 candles
YF_PERIOD_MAP = {
    "5m": "5d",
    "15m": "14d",
    "1h": "30d",
    "4h": "60d",   # fetch 1h for 60 days, resample to 4h
}


def fetch_klines(symbol, interval, limit=200):
    """Fetch Gold OHLCV klines from YFinance.

    Args:
        symbol: Ignored (always fetches GC=F for Gold).
        interval: Timeframe ("5m", "15m", "1h", "4h").
        limit: Max candles to return.

    Returns:
        DataFrame with open_time, open, high, low, close, volume, close_time.
    """
    yf_interval = YF_INTERVAL_MAP.get(interval, "1h")
    period = YF_PERIOD_MAP.get(interval, "30d")
    needs_resample = interval == "4h"

    try:
        ticker = yf.Ticker("GC=F")
        df = ticker.history(period=period, interval=yf_interval)

        if df.empty:
            return _empty_df()

        # Normalize before resampling so candle boundaries and timestamps are
        # consistent with the UTC timestamps returned by the ZEC feed.
        if df.index.tz is None:
            df.index = df.index.tz_localize("UTC")
        else:
            df.index = df.index.tz_convert("UTC")

        if needs_resample:
            df = resample_complete_4h(df)

        if df.empty:
            return _empty_df()

        # Standardize columns to match expected format
        df = df.reset_index()
        date_col = "Datetime" if "Datetime" in df.columns else "Date"

        result = pd.DataFrame({
            "open_time": pd.to_datetime(df[date_col], utc=True),
            "open": df["Open"].astype(float),
            "high": df["High"].astype(float),
            "low": df["Low"].astype(float),
            "close": df["Close"].astype(float),
            "volume": df["Volume"].astype(float),
        })
        result["close_time"] = result["open_time"] + INTERVAL_DURATION.get(interval, timedelta(hours=1))

        # Exclude an unfinished bar just as the Binance feed does.
        now = pd.Timestamp.now(tz="UTC")
        result = result[result["close_time"] <= now]

        # Drop rows with zero volume (market closed)
        result = result[result["volume"] > 0].reset_index(drop=True)

        if len(result) > limit:
            result = result.tail(limit).reset_index(drop=True)

        return result

    except Exception as e:
        print(f"[gold] YFinance fetch error: {e}")
        return _empty_df()


def _resample_to_4h(df):
    """Backward-compatible wrapper; incomplete four-hour bins are discarded."""
    return resample_complete_4h(df)


def _empty_df():
    return pd.DataFrame(columns=[
        "open_time", "open", "high", "low", "close", "volume", "close_time",
    ])
