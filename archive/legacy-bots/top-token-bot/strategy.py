"""Supertrend + EMA strategy — pure pandas, no backtrader dependency.

Implements the same logic as the original bot:
  - Supertrend(period=10, multiplier=3) for trend direction
  - EMA(140) for trend confirmation (long-term: >=200 candles)
  - Short-term variant uses highest-high instead of EMA

Returns buy/sell signals on the last completed candle.
"""

import numpy as np
import pandas as pd


def _true_range(df: pd.DataFrame) -> pd.Series:
    """Calculate True Range."""
    high_low = df["High"] - df["Low"]
    high_prev_close = (df["High"] - df["Close"].shift(1)).abs()
    low_prev_close = (df["Low"] - df["Close"].shift(1)).abs()
    return pd.concat([high_low, high_prev_close, low_prev_close], axis=1).max(axis=1)


def compute_supertrend(df: pd.DataFrame, period: int = 10, multiplier: float = 3.0):
    """Compute Supertrend indicator.

    Returns DataFrame with columns: supertrend, direction (1=up, -1=down).
    """
    n = len(df)
    tr = _true_range(df)
    atr = tr.rolling(window=period, min_periods=period).mean()

    midpoint = (df["High"] + df["Low"]) / 2
    basic_upper = midpoint + multiplier * atr
    basic_lower = midpoint - multiplier * atr

    direction = np.zeros(n, dtype=int)
    supertrend = np.zeros(n)

    for i in range(period, n):
        bu = basic_upper.iloc[i]
        bl = basic_lower.iloc[i]
        close = df["Close"].iloc[i]

        if i == period:
            # Initialize
            if close > midpoint.iloc[i]:
                direction[i] = 1
                supertrend[i] = bl
            else:
                direction[i] = -1
                supertrend[i] = bu
            continue

        prev_dir = direction[i - 1]
        prev_st = supertrend[i - 1]

        if prev_dir == 1:
            if close < prev_st:
                direction[i] = -1
                supertrend[i] = bu
            else:
                direction[i] = 1
                supertrend[i] = max(bl, prev_st)
        else:
            if close > prev_st:
                direction[i] = 1
                supertrend[i] = bl
            else:
                direction[i] = -1
                supertrend[i] = min(bu, prev_st)

    return pd.DataFrame(
        {"supertrend": supertrend, "direction": direction},
        index=df.index,
    )


def resample_ohlcv(df: pd.DataFrame, timeframe: str) -> pd.DataFrame:
    """Resample hourly OHLCV to a higher timeframe."""
    if timeframe == "1h":
        return df
    tf_map = {"4h": "4h", "D": "1D", "W": "1W"}
    rule = tf_map.get(timeframe, timeframe)
    resampled = df.resample(rule).agg({
        "Open": "first",
        "High": "max",
        "Low": "min",
        "Close": "last",
        "Volume": "sum",
    })
    return resampled.dropna()


def check_signals(df: pd.DataFrame, timeframe: str = "4h"):
    """Run strategy on OHLCV data and return signal info.

    Returns dict with keys:
        buy_signal, sell_signal    — bool for last completed candle
        current_position           — "buy" | "none"
        entry_price                — price at signal entry (next candle open)
        last_buy_time, last_sell_time
    """
    result = {
        "buy_signal": False,
        "sell_signal": False,
        "current_position": "none",
        "entry_price": None,
        "last_buy_time": None,
        "last_sell_time": None,
        "strategy": None,
    }

    # Resample if needed
    if timeframe != "1h":
        df = resample_ohlcv(df, timeframe)

    if len(df) < 50:
        return result

    # Compute indicators
    st = compute_supertrend(df)
    use_long = len(df) >= 200
    ema = df["Close"].ewm(span=140, adjust=False).mean() if use_long else None

    result["strategy"] = "Long-Term" if use_long else "Short-Term"

    # Simulate position tracking to find current state
    in_position = False
    last_buy_time = None
    last_sell_time = None
    highest_high = float("-inf")

    period_start = 10  # supertrend warmup
    for i in range(period_start, len(df)):
        d = st["direction"].iloc[i]
        close = df["Close"].iloc[i]
        ts = df.index[i]

        highest_high = max(highest_high, close)

        if in_position:
            if d == -1:
                in_position = False
                last_sell_time = ts
        else:
            if d == 1:
                if use_long:
                    if close > ema.iloc[i]:
                        in_position = True
                        last_buy_time = ts
                else:
                    if close >= highest_high:
                        in_position = True
                        last_buy_time = ts

    # Signal on last completed candle (index -2)
    if len(df) < 2:
        return result

    sig_idx = len(df) - 2
    d = st["direction"].iloc[sig_idx]
    close = df["Close"].iloc[sig_idx]

    # Determine current position from last buy/sell times
    if last_buy_time and (not last_sell_time or last_buy_time > last_sell_time):
        result["current_position"] = "buy"

    # Check buy signal on last completed candle
    if d == 1:
        if use_long:
            if close > ema.iloc[sig_idx]:
                result["buy_signal"] = True
        else:
            # For short-term, check if it's a new high entry
            prev_high = df["Close"].iloc[:sig_idx].max() if sig_idx > 0 else 0
            if close >= prev_high:
                result["buy_signal"] = True

    # Check sell signal
    if d == -1:
        result["sell_signal"] = True

    # Entry price = next candle's open
    next_idx = sig_idx + 1
    if next_idx < len(df):
        result["entry_price"] = float(df["Open"].iloc[next_idx])
    else:
        result["entry_price"] = float(df["Close"].iloc[sig_idx])

    result["last_buy_time"] = last_buy_time
    result["last_sell_time"] = last_sell_time
    return result
