"""Gold XAUUSD research strategy: session-aware trend pullback.

Until a Vantage XAUUSD feed is connected, GC=F data is only a proxy. Results
must not be described as Vantage execution performance.
"""

from zoneinfo import ZoneInfo

import pandas as pd


STRATEGY_ID = "gold-session-pullback-v1"
MIN_ADX = 20.0
RSI_LONG_MIN, RSI_LONG_MAX = 45.0, 68.0
RSI_SHORT_MIN, RSI_SHORT_MAX = 32.0, 55.0
ATR_STOP_MULTIPLE = 1.5
REWARD_RISK = 2.0
TRADE_SESSIONS = (("Europe/London", 8, 16), ("America/New_York", 8, 16))


def _in_liquid_session(timestamp):
    if pd.isna(timestamp):
        return False
    ts = pd.Timestamp(timestamp)
    if ts.tzinfo is None:
        return False
    if ts.weekday() >= 5:
        return False
    for zone, start_hour, end_hour in TRADE_SESSIONS:
        local = ts.tz_convert(ZoneInfo(zone))
        if start_hour <= local.hour < end_hour:
            return True
    return False


def evaluate(df, timeframe):
    latest = df.iloc[-1]
    previous = df.iloc[-2] if len(df) > 1 else latest
    close = float(latest["close"])
    atr, adx = latest.get("atr"), latest.get("adx")
    ema21, ema55 = latest.get("ema_21"), latest.get("ema_55")
    rsi, st_dir = latest.get("rsi"), latest.get("supertrend_dir")
    opened_at = latest.get("open_time", latest.name)
    # The setup is only known when this candle closes; the next-bar entry is
    # approximately at that time. Filter the decision/entry time, not the
    # beginning of a bar that may end outside the liquid session.
    decision_at = latest.get("close_time")
    if decision_at is None or pd.isna(decision_at):
        duration = {"5m": 5, "15m": 15, "1h": 60, "4h": 240}.get(timeframe, 60)
        decision_at = pd.Timestamp(opened_at) + pd.Timedelta(minutes=duration)

    result = {
        "strategy_id": STRATEGY_ID,
        "regime": "TRENDING" if not pd.isna(adx) and adx >= MIN_ADX else "NO_TRADE",
        "adx": None if pd.isna(adx) else float(adx),
        "close": close,
        "atr": None if pd.isna(atr) else float(atr),
        "signal": "NEUTRAL",
        "strength": 0,
        "stop_multiple": ATR_STOP_MULTIPLE,
        "reward_risk": REWARD_RISK,
        "reason": "No Gold setup met the rules",
    }

    values = (atr, adx, ema21, ema55, rsi, st_dir)
    if len(df) < 56 or any(pd.isna(v) for v in values):
        result["reason"] = "Insufficient completed candles or indicators"
        return result
    if timeframe == "5m":
        result["reason"] = "Gold 5m trading is disabled in this research hypothesis"
        return result
    if not _in_liquid_session(decision_at):
        result["reason"] = "Outside London/New York liquid-session window or timestamp timezone missing"
        return result
    if adx < MIN_ADX:
        result["reason"] = f"Trend filter not met (ADX {adx:.1f} < {MIN_ADX:.0f})"
        return result

    prev_close = float(previous["close"])
    prev_ema21 = previous.get("ema_21")
    long_pullback = (
        ema21 > ema55 and close > ema21 and
        (float(latest["low"]) <= ema21 or (not pd.isna(prev_ema21) and prev_close <= prev_ema21)) and
        RSI_LONG_MIN <= rsi <= RSI_LONG_MAX and st_dir == 1
    )
    short_pullback = (
        ema21 < ema55 and close < ema21 and
        (float(latest["high"]) >= ema21 or (not pd.isna(prev_ema21) and prev_close >= prev_ema21)) and
        RSI_SHORT_MIN <= rsi <= RSI_SHORT_MAX and st_dir == -1
    )

    if long_pullback:
        result.update(signal="LONG", strength=min(85, 55 + int(min(adx - MIN_ADX, 20))),
                      reason="Session trend pullback: EMA21/55 bullish, pullback reclaimed EMA21, RSI and Supertrend confirm")
    elif short_pullback:
        result.update(signal="SHORT", strength=min(85, 55 + int(min(adx - MIN_ADX, 20))),
                      reason="Session trend pullback: EMA21/55 bearish, pullback lost EMA21, RSI and Supertrend confirm")
    return result
