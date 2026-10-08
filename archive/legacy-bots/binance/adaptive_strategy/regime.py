import pandas as pd
from .config import ADX_THRESHOLD, ADX_TRENDING_ENTER, ADX_TRENDING_EXIT


def detect_regime(df, prev_regime=None):
    """Detect the current market regime from the latest candle.

    When prev_regime is provided, uses hysteresis to avoid whipsaw:
      - If previously TRENDING: stay TRENDING unless ADX < ADX_TRENDING_EXIT (22)
      - If previously RANGING: stay RANGING unless ADX >= ADX_TRENDING_ENTER (28)
    When prev_regime is None: uses original ADX_THRESHOLD (25) for backward compat.

    Returns dict with:
      - regime: "TRENDING" or "RANGING"
      - adx: current ADX value
      - trend_direction: "BULLISH", "BEARISH", or "NEUTRAL"
    """
    latest = df.iloc[-1]
    adx = latest["adx"]
    di_plus = latest["di_plus"]
    di_minus = latest["di_minus"]

    if pd.isna(adx):
        return {
            "regime": "RANGING",
            "adx": None,
            "trend_direction": "NEUTRAL",
        }

    if prev_regime is None:
        # Backward-compatible: simple threshold
        regime = "TRENDING" if adx >= ADX_THRESHOLD else "RANGING"
    elif prev_regime == "TRENDING":
        # Stay trending unless ADX drops below exit threshold
        regime = "RANGING" if adx < ADX_TRENDING_EXIT else "TRENDING"
    else:
        # prev_regime == "RANGING" (or any other value)
        # Stay ranging unless ADX rises to enter threshold
        regime = "TRENDING" if adx >= ADX_TRENDING_ENTER else "RANGING"

    if di_plus > di_minus:
        trend_direction = "BULLISH"
    elif di_minus > di_plus:
        trend_direction = "BEARISH"
    else:
        trend_direction = "NEUTRAL"

    return {
        "regime": regime,
        "adx": adx,
        "trend_direction": trend_direction,
    }


def detect_regime_series(df, adx_threshold=None):
    """Add regime and trend_direction columns to the entire DataFrame.

    Used by the backtester to walk through candle-by-candle.
    """
    threshold = adx_threshold if adx_threshold is not None else ADX_THRESHOLD
    df["regime"] = "RANGING"
    df["trend_direction"] = "NEUTRAL"

    mask_valid = df["adx"].notna()
    mask_trending = mask_valid & (df["adx"] >= threshold)
    mask_ranging = mask_valid & (df["adx"] < threshold)

    df.loc[mask_trending, "regime"] = "TRENDING"
    df.loc[mask_ranging, "regime"] = "RANGING"

    mask_bullish = mask_valid & (df["di_plus"] > df["di_minus"])
    mask_bearish = mask_valid & (df["di_minus"] > df["di_plus"])

    df.loc[mask_bullish, "trend_direction"] = "BULLISH"
    df.loc[mask_bearish, "trend_direction"] = "BEARISH"

    return df
