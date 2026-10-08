import pandas as pd
from .config import (
    RSI_OVERBOUGHT, RSI_OVERSOLD, ATR_MULTIPLIER,
    SHORT_TIMEFRAMES, KLINE_LIMIT,
    VOL_ATR_RATIO_MIN, VOL_VOLUME_RATIO_MIN, VOL_CANDLE_BODY_MIN,
    VOL_ATR_MULTIPLIER, VOL_TAKE_PROFIT_RR, VOL_TREND_TF,
    VOL_REQUIRE_TRENDING,
)
from .indicators import add_all_emas
from .regime import detect_regime


def check_higher_tf_trend(coin, timeframe):
    """Check higher timeframe trend direction to confirm or block short TF signals.

    Fetches the higher TF (e.g. 1h for 5m trades, 4h for 15m trades) and checks
    EMA8 vs EMA21 trend direction.

    Returns: (trend: "BULLISH"|"BEARISH"|"NEUTRAL", details: dict)
    - BULLISH: only LONG entries allowed on lower TF
    - BEARISH: only SHORT entries allowed on lower TF
    - NEUTRAL: no entries (EMAs converging)

    On failure returns ("NEUTRAL", {}) — block trade for safety.
    """
    from hl_data.data_fetcher import fetch_klines

    trend_tf = VOL_TREND_TF.get(timeframe)
    if not trend_tf:
        return "NEUTRAL", {}

    try:
        df_trend = fetch_klines(coin, trend_tf, limit=KLINE_LIMIT)
        if df_trend.empty or len(df_trend) < 25:
            return "NEUTRAL", {}
        df_trend = add_all_emas(df_trend)
        latest = df_trend.iloc[-1]
        ema8 = latest.get("ema_8")
        ema21 = latest.get("ema_21")
        if ema8 is None or ema21 is None or pd.isna(ema8) or pd.isna(ema21):
            return "NEUTRAL", {}

        close = latest["close"]
        ema_gap_pct = abs(ema8 - ema21) / close * 100 if close else 0
        details = {"tf": trend_tf, "ema8": ema8, "ema21": ema21, "gap_pct": ema_gap_pct}

        if ema8 > ema21:
            return "BULLISH", details
        elif ema8 < ema21:
            return "BEARISH", details
        else:
            return "NEUTRAL", details
    except Exception:
        return "NEUTRAL", {}


def evaluate_trending_signal(df):
    """Evaluate signal in trending regime using tiered confirmations.

    Core: EMA8 vs EMA21 cross (required)
    Confirmations: MACD direction, EMA55 alignment, Supertrend direction
    Signal fires if: EMA cross + at least 1/3 confirmations agree
    Strength: scales with confirmation count (1/3=weak, 2/3=moderate, 3/3=strong)
    Volume: strength modifier only, not a gate

    Returns (signal, strength, reason).
    """
    latest = df.iloc[-1]
    close = latest["close"]
    ema_8 = latest["ema_8"]
    ema_21 = latest["ema_21"]
    ema_55 = latest["ema_55"]
    macd_hist = latest["macd_hist"]
    st_dir = latest["supertrend_dir"]
    vol_ratio = latest.get("volume_ratio", 1.0)

    if any(pd.isna(v) for v in [ema_8, ema_21, ema_55, macd_hist]):
        return "NEUTRAL", 0, "Insufficient indicator data"

    if pd.isna(vol_ratio):
        vol_ratio = 1.0

    # Core condition: EMA cross
    ema_cross_bull = ema_8 > ema_21
    ema_cross_bear = ema_8 < ema_21

    if not ema_cross_bull and not ema_cross_bear:
        return "NEUTRAL", 0, "EMAs converging, no cross"

    # Count confirmations for the direction of the EMA cross
    if ema_cross_bull:
        confirms = []
        if macd_hist > 0:
            confirms.append("MACD bullish")
        if close > ema_55:
            confirms.append("EMA55 aligned")
        if st_dir == 1:
            confirms.append("Supertrend bullish")
        direction = "LONG"
    else:
        confirms = []
        if macd_hist < 0:
            confirms.append("MACD bearish")
        if close < ema_55:
            confirms.append("EMA55 aligned")
        if st_dir == -1:
            confirms.append("Supertrend bearish")
        direction = "SHORT"

    n_confirms = len(confirms)

    if n_confirms == 0:
        reasons = [f"EMA {'bullish' if ema_cross_bull else 'bearish'} cross"]
        reasons.append("but 0/3 confirmations")
        return "NEUTRAL", 0, ", ".join(reasons)

    # Signal fires: EMA cross + at least 1 confirmation
    ema_gap = abs(ema_8 - ema_21) / close * 100 if close else 0
    base_strength = ema_gap * 3 + 5

    # Scale by confirmation tier
    tier_bonus = {1: 10, 2: 25, 3: 45}[n_confirms]
    vol_bonus = min(vol_ratio, 2.0) * 5 if vol_ratio >= 1.0 else 0

    strength = min(100, max(1, int(base_strength + tier_bonus + vol_bonus)))

    reasons = []
    cross_label = ">" if ema_cross_bull else "<"
    reasons.append(f"EMA8({ema_8:.2f}){cross_label}EMA21({ema_21:.2f})")
    reasons.extend(confirms)
    tier_label = {1: "weak", 2: "moderate", 3: "strong"}[n_confirms]
    reasons.append(f"{n_confirms}/3 confirms ({tier_label})")

    return direction, strength, ", ".join(reasons)


def evaluate_ranging_signal(df):
    """Evaluate signal in ranging regime using BB + RSI mean reversion.

    LONG: close <= BB lower AND RSI < RSI_OVERSOLD (35)
    SHORT: close >= BB upper AND RSI > RSI_OVERBOUGHT (65)
    Volume: strength modifier only, not a gate

    Returns (signal, strength, reason).
    """
    latest = df.iloc[-1]
    close = latest["close"]
    rsi = latest["rsi"]
    bb_upper = latest["bb_upper"]
    bb_lower = latest["bb_lower"]
    bb_middle = latest["bb_middle"]
    vol_ratio = latest.get("volume_ratio", 1.0)

    if any(pd.isna(v) for v in [rsi, bb_upper, bb_lower, bb_middle]):
        return "NEUTRAL", 0, "Insufficient indicator data"

    if pd.isna(vol_ratio):
        vol_ratio = 1.0

    bb_width = (bb_upper - bb_lower) / bb_middle * 100 if bb_middle else 0

    if close <= bb_lower and rsi < RSI_OVERSOLD:
        bb_pen = (bb_lower - close) / bb_middle * 100 if bb_middle else 0
        rsi_ext = RSI_OVERSOLD - rsi
        vol_bonus = min(vol_ratio, 2.0) * 5 if vol_ratio >= 1.0 else 0

        strength = min(100, int(
            bb_pen * 5 * 0.40 +       # BB penetration: 40%
            rsi_ext * 2 * 0.40 +      # RSI extremity: 40%
            vol_bonus +               # Volume bonus
            min(bb_width, 10) * 0.10  # BB width: 10%
        ))
        strength = max(1, strength)

        reason = (f"Price({close:.2f}) at/below BB lower({bb_lower:.2f}), "
                  f"RSI oversold({rsi:.1f})")
        return "LONG", strength, reason

    elif close >= bb_upper and rsi > RSI_OVERBOUGHT:
        bb_pen = (close - bb_upper) / bb_middle * 100 if bb_middle else 0
        rsi_ext = rsi - RSI_OVERBOUGHT
        vol_bonus = min(vol_ratio, 2.0) * 5 if vol_ratio >= 1.0 else 0

        strength = min(100, int(
            bb_pen * 5 * 0.40 +
            rsi_ext * 2 * 0.40 +
            vol_bonus +
            min(bb_width, 10) * 0.10
        ))
        strength = max(1, strength)

        reason = (f"Price({close:.2f}) at/above BB upper({bb_upper:.2f}), "
                  f"RSI overbought({rsi:.1f})")
        return "SHORT", strength, reason

    # Explain partial conditions
    if close <= bb_lower:
        reason = f"Price at lower BB but RSI not oversold ({rsi:.1f})"
    elif close >= bb_upper:
        reason = f"Price at upper BB but RSI not overbought ({rsi:.1f})"
    elif rsi < RSI_OVERSOLD:
        reason = f"RSI oversold ({rsi:.1f}) but price not at lower BB"
    elif rsi > RSI_OVERBOUGHT:
        reason = f"RSI overbought ({rsi:.1f}) but price not at upper BB"
    else:
        reason = "No signal conditions met in ranging market"

    return "NEUTRAL", 0, reason


def evaluate_short_tf_signal(df):
    """Volatility window detection for short timeframes.

    Fires ONLY when ALL conditions met:
    1. ATR expanding (atr_ratio > VOL_ATR_RATIO_MIN)
    2. Volume confirms (volume_ratio > VOL_VOLUME_RATIO_MIN)
    3. Directional candle (candle_body_pct > VOL_CANDLE_BODY_MIN)
    4. Direction: bearish candle + close < EMA21 → SHORT
                  bullish candle + close > EMA21 → LONG

    Most candles return NEUTRAL — this is intentional (selective entry).
    Returns (signal, strength, reason).
    """
    latest = df.iloc[-1]
    atr_ratio = latest.get("atr_ratio")
    volume_ratio = latest.get("volume_ratio")
    candle_body_pct = latest.get("candle_body_pct")
    ema_21 = latest.get("ema_21")
    close = latest["close"]
    open_price = latest["open"]

    # Check required indicators are available
    checks = {"atr_ratio": atr_ratio, "volume_ratio": volume_ratio,
              "candle_body_pct": candle_body_pct, "ema_21": ema_21}
    for name, val in checks.items():
        if val is None or pd.isna(val):
            return "NEUTRAL", 0, f"{name} not available"

    # Gate 1: Volatility spike
    if atr_ratio < VOL_ATR_RATIO_MIN:
        return "NEUTRAL", 0, f"Low volatility (ATR ratio {atr_ratio:.2f} < {VOL_ATR_RATIO_MIN})"

    # Gate 2: Volume confirmation
    if volume_ratio < VOL_VOLUME_RATIO_MIN:
        return "NEUTRAL", 0, f"Low volume (ratio {volume_ratio:.2f} < {VOL_VOLUME_RATIO_MIN})"

    # Gate 3: Directional candle
    if candle_body_pct < VOL_CANDLE_BODY_MIN:
        return "NEUTRAL", 0, f"Indecisive candle (body {candle_body_pct:.2f}% < {VOL_CANDLE_BODY_MIN}%)"

    # Determine direction: candle direction + EMA alignment
    is_bearish_candle = close < open_price
    is_bullish_candle = close > open_price

    if is_bearish_candle and close < ema_21:
        direction = "SHORT"
    elif is_bullish_candle and close > ema_21:
        direction = "LONG"
    else:
        return "NEUTRAL", 0, f"No EMA alignment (close={close:.2f}, EMA21={ema_21:.2f})"

    # Strength: combine ATR ratio intensity, volume, and candle body
    atr_score = min(40, int((atr_ratio - 1.0) * 80))       # 0-40 based on ATR spike
    vol_score = min(30, int((volume_ratio - 1.0) * 30))     # 0-30 based on volume
    body_score = min(30, int(candle_body_pct * 15))          # 0-30 based on candle body
    strength = max(1, min(100, atr_score + vol_score + body_score))

    reason = (f"Vol spike: ATR_ratio={atr_ratio:.2f}, vol={volume_ratio:.1f}x, "
              f"body={candle_body_pct:.2f}%, close {'<' if direction == 'SHORT' else '>'} "
              f"EMA21({ema_21:.2f})")

    return direction, strength, reason


def evaluate_signals(df, prev_regime=None, timeframe=None):
    """Route to appropriate sub-strategy based on timeframe and regime.

    Args:
        df: DataFrame with all indicators added.
        prev_regime: previous regime string for hysteresis (None = no hysteresis).
        timeframe: candle timeframe string (e.g. "5m", "1h"). Short TFs use
                   volatility window detection; longer TFs use regime-based strategy.

    Returns dict with signal, strength, regime, indicators, stop_loss, and reason.
    """
    regime_info = detect_regime(df, prev_regime=prev_regime)
    latest = df.iloc[-1]
    close = latest["close"]
    atr = latest.get("atr", None)

    is_short_tf = timeframe in SHORT_TIMEFRAMES if timeframe else False

    if is_short_tf:
        if VOL_REQUIRE_TRENDING and regime_info["regime"] != "TRENDING":
            signal, strength, reason = "NEUTRAL", 0, "Ranging regime — short TF blocked"
        else:
            signal, strength, reason = evaluate_short_tf_signal(df)
    elif regime_info["regime"] == "TRENDING":
        signal, strength, reason = evaluate_trending_signal(df)
    else:
        signal, strength, reason = evaluate_ranging_signal(df)

    # ATR-based stop loss and take profit
    stop_loss = None
    take_profit = None
    if atr is not None and not pd.isna(atr) and signal != "NEUTRAL":
        atr_mult = VOL_ATR_MULTIPLIER if is_short_tf else ATR_MULTIPLIER
        tp_ratio = VOL_TAKE_PROFIT_RR if is_short_tf else 2.0
        risk = atr * atr_mult
        if signal == "LONG":
            stop_loss = close - risk
            take_profit = close + risk * tp_ratio
        elif signal == "SHORT":
            stop_loss = close + risk
            take_profit = close - risk * tp_ratio

    return {
        "signal": signal,
        "strength": strength,
        "regime": regime_info["regime"],
        "adx": regime_info["adx"],
        "close": close,
        "stop_loss": stop_loss,
        "take_profit": take_profit,
        "indicators": {
            "ema_8": latest.get("ema_8", None),
            "ema_21": latest.get("ema_21", None),
            "ema_55": latest.get("ema_55", None),
            "macd_diff": latest.get("macd_hist", None),
            "rsi": latest.get("rsi", None),
            "bb_upper": latest.get("bb_upper", None),
            "bb_lower": latest.get("bb_lower", None),
            "supertrend": latest.get("supertrend", None),
            "atr": atr,
            "volume_ratio": latest.get("volume_ratio", None),
            "atr_ratio": latest.get("atr_ratio", None),
            "candle_body_pct": latest.get("candle_body_pct", None),
        },
        "reason": reason,
    }


def scan_historical_signals(df, timeframe):
    """Scan all candles for adaptive signals. Used for historical display."""
    from .regime import detect_regime as _detect

    is_short_tf = timeframe in SHORT_TIMEFRAMES

    signals = []
    # Need enough rows for indicators to be valid
    for i in range(55, len(df)):
        row = df.iloc[i]
        close = row["close"]
        adx = row.get("adx", None)
        rsi = row.get("rsi", None)

        if pd.isna(adx) if adx is not None else True:
            continue

        # Determine regime for this candle
        regime = "TRENDING" if adx >= 25 else "RANGING"

        signal = None
        strength = 0

        if is_short_tf:
            # Short TF: Volatility window detection
            atr_ratio = row.get("atr_ratio")
            vol_ratio = row.get("volume_ratio", 1.0)
            candle_body = row.get("candle_body_pct", 0)
            ema_21 = row.get("ema_21")
            open_p = row.get("open")

            if (atr_ratio is not None and not pd.isna(atr_ratio)
                    and atr_ratio >= VOL_ATR_RATIO_MIN
                    and vol_ratio >= VOL_VOLUME_RATIO_MIN
                    and candle_body >= VOL_CANDLE_BODY_MIN
                    and ema_21 is not None and not pd.isna(ema_21)):
                is_bearish = close < open_p
                is_bullish = close > open_p
                if is_bearish and close < ema_21:
                    signal = "SHORT"
                    strength = min(100, max(1, int((atr_ratio - 1.0) * 80)))
                elif is_bullish and close > ema_21:
                    signal = "LONG"
                    strength = min(100, max(1, int((atr_ratio - 1.0) * 80)))
        elif regime == "TRENDING":
            ema_8 = row.get("ema_8", None)
            ema_21 = row.get("ema_21", None)
            ema_55 = row.get("ema_55", None)
            macd_hist = row.get("macd_hist", None)
            st_dir = row.get("supertrend_dir", 0)

            if any(pd.isna(v) for v in [ema_8, ema_21, ema_55, macd_hist]
                   if v is not None):
                continue

            # Tiered: EMA cross (required) + count confirmations
            ema_cross_bull = ema_8 > ema_21
            ema_cross_bear = ema_8 < ema_21

            if ema_cross_bull:
                n_confirms = sum([
                    macd_hist > 0,
                    close > ema_55,
                    st_dir == 1,
                ])
                if n_confirms >= 1:
                    signal = "LONG"
                    ema_gap = abs(ema_8 - ema_21) / close * 100 if close else 0
                    tier_bonus = {1: 10, 2: 25, 3: 45}[n_confirms]
                    strength = min(100, max(1, int(ema_gap * 3 + tier_bonus)))
            elif ema_cross_bear:
                n_confirms = sum([
                    macd_hist < 0,
                    close < ema_55,
                    st_dir == -1,
                ])
                if n_confirms >= 1:
                    signal = "SHORT"
                    ema_gap = abs(ema_8 - ema_21) / close * 100 if close else 0
                    tier_bonus = {1: 10, 2: 25, 3: 45}[n_confirms]
                    strength = min(100, max(1, int(ema_gap * 3 + tier_bonus)))
        else:
            bb_upper = row.get("bb_upper", None)
            bb_lower = row.get("bb_lower", None)
            bb_middle = row.get("bb_middle", None)

            if any(pd.isna(v) for v in [rsi, bb_upper, bb_lower]
                   if v is not None):
                continue

            if close <= bb_lower and rsi < RSI_OVERSOLD:
                signal = "LONG"
                bb_dist = ((bb_lower - close) / bb_middle * 100
                           if bb_middle else 0)
                rsi_dist = RSI_OVERSOLD - rsi
                strength = min(100, max(1, int(bb_dist * 5 + rsi_dist * 2)))
            elif close >= bb_upper and rsi > RSI_OVERBOUGHT:
                signal = "SHORT"
                bb_dist = ((close - bb_upper) / bb_middle * 100
                           if bb_middle else 0)
                rsi_dist = rsi - RSI_OVERBOUGHT
                strength = min(100, max(1, int(bb_dist * 5 + rsi_dist * 2)))

        if signal:
            signals.append({
                "time": row["open_time"],
                "timeframe": timeframe,
                "signal": signal,
                "strength": strength,
                "regime": regime,
                "close": close,
                "adx": adx,
                "rsi": rsi,
            })

    return signals
