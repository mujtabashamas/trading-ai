"""DXY (US Dollar Index) trend filter for GOLD/SILVER.

Gold has ~-0.85 inverse correlation with DXY.
When DXY is bullish (trending up), suppress GOLD/SILVER LONG signals.
When DXY is bearish (trending down), suppress GOLD/SILVER SHORT signals.

Uses yfinance (free, no API key needed). Cached 1 hour.
"""

import time

_cache = {}
_CACHE_TTL = 3600  # 1 hour

try:
    import yfinance as yf
    _YF_AVAILABLE = True
except ImportError:
    _YF_AVAILABLE = False


def get_dxy_trend() -> str:
    """Returns 'bullish', 'bearish', or 'neutral' based on DXY EMA alignment.

    Bullish DXY = bearish for gold (suppress LONG signals).
    Bearish DXY = bullish for gold (suppress SHORT signals).
    """
    if not _YF_AVAILABLE:
        return "neutral"

    entry = _cache.get("dxy")
    if entry and time.time() - entry["ts"] < _CACHE_TTL:
        return entry["data"]

    try:
        dxy = yf.download("DX-Y.NYB", period="3mo", interval="4h", progress=False)
        if dxy.empty or len(dxy) < 50:
            return "neutral"

        close = dxy["Close"].squeeze()
        ema20 = close.ewm(span=20).mean()
        ema50 = close.ewm(span=50).mean()

        last_ema20 = float(ema20.iloc[-1])
        last_ema50 = float(ema50.iloc[-1])

        if last_ema20 > last_ema50 * 1.002:  # 0.2% gap required to confirm trend
            trend = "bullish"
        elif last_ema20 < last_ema50 * 0.998:
            trend = "bearish"
        else:
            trend = "neutral"

        _cache["dxy"] = {"data": trend, "ts": time.time()}
        return trend
    except Exception:
        return "neutral"


def dxy_signal_adjustment(coin: str, signal: str) -> tuple:
    """Apply DXY filter for metals. Returns (adjusted_signal, reason_suffix).

    For GOLD and SILVER only. Other coins are unaffected.
    """
    if not any(x in coin.upper() for x in ["GOLD", "SILVER", "XAU", "XAG"]):
        return signal, ""

    dxy_trend = get_dxy_trend()

    if dxy_trend == "bullish" and signal == "LONG":
        return "NEUTRAL", " [DXY bullish — LONG suppressed]"
    elif dxy_trend == "bearish" and signal == "SHORT":
        return "NEUTRAL", " [DXY bearish — SHORT suppressed]"

    return signal, f" [DXY:{dxy_trend}]"
