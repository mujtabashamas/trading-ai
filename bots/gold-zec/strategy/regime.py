import pandas as pd
from .config import ADX_THRESHOLD, ADX_TRENDING_ENTER, ADX_TRENDING_EXIT


def detect_regime(df, prev_regime=None):
    latest = df.iloc[-1]
    adx = latest["adx"]
    di_plus = latest["di_plus"]
    di_minus = latest["di_minus"]

    if pd.isna(adx):
        return {"regime": "RANGING", "adx": None, "trend_direction": "NEUTRAL"}

    if prev_regime is None:
        regime = "TRENDING" if adx >= ADX_THRESHOLD else "RANGING"
    elif prev_regime == "TRENDING":
        regime = "RANGING" if adx < ADX_TRENDING_EXIT else "TRENDING"
    else:
        regime = "TRENDING" if adx >= ADX_TRENDING_ENTER else "RANGING"

    if di_plus > di_minus:
        trend_direction = "BULLISH"
    elif di_minus > di_plus:
        trend_direction = "BEARISH"
    else:
        trend_direction = "NEUTRAL"

    return {"regime": regime, "adx": adx, "trend_direction": trend_direction}
