import pandas as pd
from .config import RSI_OVERBOUGHT, RSI_OVERSOLD


def evaluate_signals(df):
    """Evaluate the latest candle for LONG/SHORT/NEUTRAL signal.

    LONG: price <= lower BB AND RSI < oversold threshold
    SHORT: price >= upper BB AND RSI > overbought threshold

    Returns dict with signal, strength (0-100), price, RSI, and BB values.
    """
    latest = df.iloc[-1]
    close = latest["close"]
    rsi = latest["rsi"]
    bb_upper = latest["bb_upper"]
    bb_lower = latest["bb_lower"]
    bb_middle = latest["bb_middle"]

    if any(pd.isna(v) for v in [rsi, bb_upper, bb_lower]):
        return {
            "signal": "NEUTRAL",
            "strength": 0,
            "close": close,
            "rsi": None,
            "bb_upper": bb_upper,
            "bb_middle": bb_middle,
            "bb_lower": bb_lower,
            "reason": "Insufficient data",
        }

    signal = "NEUTRAL"
    strength = 0
    reason = "No signal conditions met"

    if close <= bb_lower and rsi < RSI_OVERSOLD:
        signal = "LONG"
        # Strength: how far below band + how oversold
        bb_distance = (bb_lower - close) / bb_middle * 100 if bb_middle else 0
        rsi_distance = RSI_OVERSOLD - rsi
        strength = min(100, int(bb_distance * 5 + rsi_distance * 2))
        reason = f"Price at/below lower BB, RSI oversold ({rsi:.1f})"
    elif close >= bb_upper and rsi > RSI_OVERBOUGHT:
        signal = "SHORT"
        bb_distance = (close - bb_upper) / bb_middle * 100 if bb_middle else 0
        rsi_distance = rsi - RSI_OVERBOUGHT
        strength = min(100, int(bb_distance * 5 + rsi_distance * 2))
        reason = f"Price at/above upper BB, RSI overbought ({rsi:.1f})"
    elif close <= bb_lower:
        reason = f"Price at lower BB but RSI not oversold ({rsi:.1f})"
    elif close >= bb_upper:
        reason = f"Price at upper BB but RSI not overbought ({rsi:.1f})"
    elif rsi < RSI_OVERSOLD:
        reason = f"RSI oversold ({rsi:.1f}) but price not at lower BB"
    elif rsi > RSI_OVERBOUGHT:
        reason = f"RSI overbought ({rsi:.1f}) but price not at upper BB"

    return {
        "signal": signal,
        "strength": strength,
        "close": close,
        "rsi": rsi,
        "bb_upper": bb_upper,
        "bb_middle": bb_middle,
        "bb_lower": bb_lower,
        "reason": reason,
    }


def scan_historical_signals(df, timeframe):
    """Scan all candles in df for LONG/SHORT signals.

    Returns a list of dicts for each candle that triggered a signal.
    """
    signals = []
    for i in range(len(df)):
        row = df.iloc[i]
        close = row["close"]
        rsi = row["rsi"]
        bb_upper = row["bb_upper"]
        bb_lower = row["bb_lower"]
        bb_middle = row["bb_middle"]

        if any(pd.isna(v) for v in [rsi, bb_upper, bb_lower]):
            continue

        signal = None
        strength = 0

        if close <= bb_lower and rsi < RSI_OVERSOLD:
            signal = "LONG"
            bb_distance = (bb_lower - close) / bb_middle * 100 if bb_middle else 0
            rsi_distance = RSI_OVERSOLD - rsi
            strength = min(100, int(bb_distance * 5 + rsi_distance * 2))
        elif close >= bb_upper and rsi > RSI_OVERBOUGHT:
            signal = "SHORT"
            bb_distance = (close - bb_upper) / bb_middle * 100 if bb_middle else 0
            rsi_distance = rsi - RSI_OVERBOUGHT
            strength = min(100, int(bb_distance * 5 + rsi_distance * 2))

        if signal:
            signals.append({
                "time": row["open_time"],
                "timeframe": timeframe,
                "signal": signal,
                "strength": strength,
                "close": close,
                "rsi": rsi,
                "bb_upper": bb_upper,
                "bb_lower": bb_lower,
            })

    return signals
