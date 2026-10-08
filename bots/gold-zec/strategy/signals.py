"""Strategy dispatch and shared signal/risk output formatting."""

import pandas as pd

from . import gold, zec
from .config import KLINE_LIMIT, ZEC_TREND_TF
from .indicators import add_all_emas


STRATEGIES = {"ZEC": zec, "GOLD": gold}


def check_higher_tf_trend(coin, timeframe, fetch_fn):
    """Return the higher-timeframe EMA trend for ZEC's short-TF filter."""
    trend_tf = ZEC_TREND_TF.get(timeframe)
    if not trend_tf:
        return "NEUTRAL", {}
    try:
        df = fetch_fn(coin, trend_tf, limit=KLINE_LIMIT)
        if df.empty or len(df) < 55:
            return "NEUTRAL", {}
        df = add_all_emas(df)
        row = df.iloc[-1]
        ema8, ema21, ema55 = row.get("ema_8"), row.get("ema_21"), row.get("ema_55")
        if any(pd.isna(v) for v in (ema8, ema21, ema55)):
            return "NEUTRAL", {}
        direction = "BULLISH" if ema8 > ema21 > ema55 else "BEARISH" if ema8 < ema21 < ema55 else "NEUTRAL"
        return direction, {"tf": trend_tf, "ema8": float(ema8), "ema21": float(ema21), "ema55": float(ema55)}
    except Exception:
        return "NEUTRAL", {}


def evaluate_signals(df, prev_regime=None, timeframe=None, coin=None):
    coin_key = (coin or "").upper()
    strategy = STRATEGIES.get(coin_key)
    if strategy is None:
        raise ValueError(f"No strategy configured for {coin!r}")

    result = strategy.evaluate(df, timeframe or "1h")
    side = result["signal"]
    close, atr = result.get("close"), result.get("atr")
    stop_loss = take_profit = None
    if side != "NEUTRAL" and atr is not None and not pd.isna(atr):
        risk = float(atr) * result["stop_multiple"]
        if side == "LONG":
            stop_loss = close - risk
            take_profit = close + risk * result["reward_risk"]
        else:
            stop_loss = close + risk
            take_profit = close - risk * result["reward_risk"]

    latest = df.iloc[-1]
    opened_at = latest.get("open_time", latest.name)
    closed_at = latest.get("close_time")
    return {
        **result,
        "candle_open_time": opened_at,
        "candle_close_time": closed_at,
        "stop_loss": stop_loss,
        "take_profit": take_profit,
        "indicators": {
            "ema_8": latest.get("ema_8"),
            "ema_21": latest.get("ema_21"),
            "ema_55": latest.get("ema_55"),
            "macd_diff": latest.get("macd_hist"),
            "rsi": latest.get("rsi"),
            "bb_upper": latest.get("bb_upper"),
            "bb_lower": latest.get("bb_lower"),
            "supertrend": latest.get("supertrend"),
            "atr": latest.get("atr"),
            "volume_ratio": latest.get("volume_ratio"),
            "atr_ratio": latest.get("atr_ratio"),
        },
    }
