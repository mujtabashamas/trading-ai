"""ZECUSDT Futures strategy: regime-aware breakout, trend, and range logic.

This is a research hypothesis. It does not place orders and has not been
validated for live trading.
"""

import pandas as pd


STRATEGY_ID = "zec-regime-breakout-v1"
BREAKOUT_LOOKBACK = 20
MIN_ADX_TREND = 25.0
MAX_ADX_RANGE = 20.0
MIN_ATR_RATIO = 1.25
MIN_VOLUME_RATIO = 1.10
ATR_STOP_MULTIPLE = 1.8
REWARD_RISK = 2.0


def evaluate(df, timeframe):
    latest = df.iloc[-1]
    previous = df.iloc[-(BREAKOUT_LOOKBACK + 1):-1]
    close = float(latest["close"])
    atr = latest.get("atr")
    adx = latest.get("adx")
    ema8, ema21, ema55 = (latest.get("ema_8"), latest.get("ema_21"), latest.get("ema_55"))
    macd_hist = latest.get("macd_hist")
    rsi = latest.get("rsi")
    atr_ratio = latest.get("atr_ratio")
    volume_ratio = latest.get("volume_ratio")
    bb_upper, bb_lower = latest.get("bb_upper"), latest.get("bb_lower")
    st_dir = latest.get("supertrend_dir")

    base = {
        "strategy_id": STRATEGY_ID,
        "regime": "UNKNOWN" if pd.isna(adx) else ("TRENDING" if adx >= MIN_ADX_TREND else "RANGING"),
        "adx": None if pd.isna(adx) else float(adx),
        "close": close,
        "atr": None if pd.isna(atr) else float(atr),
        "signal": "NEUTRAL",
        "strength": 0,
        "stop_multiple": ATR_STOP_MULTIPLE,
        "reward_risk": REWARD_RISK,
        "reason": "No ZEC setup met the rules",
    }
    if len(previous) < BREAKOUT_LOOKBACK or any(pd.isna(v) for v in (atr, adx, ema8, ema21, ema55, macd_hist, rsi)):
        base["reason"] = "Insufficient completed candles or indicators"
        return base

    side = None
    strength = 0
    reason = ""

    # Short timeframes use a confirmed volatility and range breakout.
    if timeframe in ("5m", "15m"):
        if pd.isna(atr_ratio) or pd.isna(volume_ratio):
            base["reason"] = "ATR/volume confirmation unavailable"
            return base
        prior_high = float(previous["high"].max())
        prior_low = float(previous["low"].min())
        if atr_ratio >= MIN_ATR_RATIO and volume_ratio >= MIN_VOLUME_RATIO:
            if close > prior_high and close > ema21 and st_dir == 1:
                side = "LONG"
                strength = min(100, 55 + int((atr_ratio - MIN_ATR_RATIO) * 20) + int((volume_ratio - MIN_VOLUME_RATIO) * 15))
                reason = f"20-bar high breakout with ATR {atr_ratio:.2f}x, volume {volume_ratio:.2f}x, Supertrend bullish"
            elif close < prior_low and close < ema21 and st_dir == -1:
                side = "SHORT"
                strength = min(100, 55 + int((atr_ratio - MIN_ATR_RATIO) * 20) + int((volume_ratio - MIN_VOLUME_RATIO) * 15))
                reason = f"20-bar low breakout with ATR {atr_ratio:.2f}x, volume {volume_ratio:.2f}x, Supertrend bearish"

    # Higher timeframes follow aligned momentum in trends and fade stretched
    # Bollinger extremes only when ADX says the market is not trending.
    elif adx >= MIN_ADX_TREND:
        if ema8 > ema21 > ema55 and macd_hist > 0 and close > ema8 and st_dir == 1:
            side, strength = "LONG", min(100, 60 + int(min(adx - MIN_ADX_TREND, 20)))
            reason = "Trend continuation: EMA8/21/55 aligned, MACD and Supertrend bullish"
        elif ema8 < ema21 < ema55 and macd_hist < 0 and close < ema8 and st_dir == -1:
            side, strength = "SHORT", min(100, 60 + int(min(adx - MIN_ADX_TREND, 20)))
            reason = "Trend continuation: EMA8/21/55 aligned, MACD and Supertrend bearish"
    elif adx <= MAX_ADX_RANGE and not pd.isna(bb_upper) and not pd.isna(bb_lower):
        if close <= bb_lower and rsi < 30:
            side, strength, reason = "LONG", min(75, 50 + int(30 - rsi)), "Range reversion: close below lower Bollinger Band and RSI below 30"
        elif close >= bb_upper and rsi > 70:
            side, strength, reason = "SHORT", min(75, 50 + int(rsi - 70)), "Range reversion: close above upper Bollinger Band and RSI above 70"

    if side:
        base.update(signal=side, strength=strength, reason=reason)
    return base
