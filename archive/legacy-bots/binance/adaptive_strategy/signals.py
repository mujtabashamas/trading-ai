import pandas as pd
from .config import (
    RSI_OVERBOUGHT, RSI_OVERSOLD, ATR_MULTIPLIER,
    SHORT_TIMEFRAMES, KLINE_LIMIT, COIN_PARAMS,
    VOL_ATR_RATIO_MIN, VOL_VOLUME_RATIO_MIN, VOL_CANDLE_BODY_MIN,
    VOL_ATR_MULTIPLIER, VOL_TAKE_PROFIT_RR, VOL_TREND_TF,
    VOL_REQUIRE_TRENDING, MIN_CONFIRMS_TRENDING,
    EXHAUSTION_RSI_OB, EXHAUSTION_RSI_OS,
    EXHAUSTION_EMA_DISTANCE_PCT, EXHAUSTION_STRENGTH_BASE,
    CAUTION_EMA_DISTANCE_PCT, CAUTION_RSI_OB, CAUTION_RSI_OS,
    LATE_ENTRY_EMA_DISTANCE_PCT,
    TAKE_PROFIT_MIN_RR, TAKE_PROFIT_MAX_RR,
    get_coin_param,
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
    from binance_data.data_fetcher import fetch_klines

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

    if n_confirms < MIN_CONFIRMS_TRENDING:
        reasons = [f"EMA {'bullish' if ema_cross_bull else 'bearish'} cross"]
        reasons.append(f"but {n_confirms}/3 confirms < {MIN_CONFIRMS_TRENDING} required")
        return "NEUTRAL", 0, ", ".join(reasons)

    # Signal fires: EMA cross + enough confirmations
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


def evaluate_short_tf_signal(df, coin=None, timeframe=None):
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
    # Resolve per-coin + per-TF thresholds
    atr_ratio_min = get_coin_param(coin, "VOL_ATR_RATIO_MIN", timeframe) if coin else VOL_ATR_RATIO_MIN
    vol_ratio_min = get_coin_param(coin, "VOL_VOLUME_RATIO_MIN", timeframe) if coin else VOL_VOLUME_RATIO_MIN
    body_min = get_coin_param(coin, "VOL_CANDLE_BODY_MIN", timeframe) if coin else VOL_CANDLE_BODY_MIN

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
    if atr_ratio < atr_ratio_min:
        return "NEUTRAL", 0, f"Low volatility (ATR ratio {atr_ratio:.2f} < {atr_ratio_min})"

    # Gate 2: Volume confirmation
    if volume_ratio < vol_ratio_min:
        return "NEUTRAL", 0, f"Low volume (ratio {volume_ratio:.2f} < {vol_ratio_min})"

    # Gate 3: Directional candle
    if candle_body_pct < body_min:
        return "NEUTRAL", 0, f"Indecisive candle (body {candle_body_pct:.2f}% < {body_min}%)"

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


def evaluate_exhaustion_signal(df):
    """Detect reversal/exhaustion signals when price is overextended.

    Fires SHORT when price is far above EMA21 + RSI overbought (potential top).
    Fires LONG when price is far below EMA21 + RSI oversold (potential bottom).
    This catches reversals that trend-following (EMA cross) misses.

    Returns (signal, strength, reason).
    """
    latest = df.iloc[-1]
    close = latest["close"]
    ema_21 = latest.get("ema_21")
    rsi = latest.get("rsi")
    vol_ratio = latest.get("volume_ratio", 1.0)
    macd_hist = latest.get("macd_hist")

    if any(v is None or pd.isna(v) for v in [ema_21, rsi]):
        return "NEUTRAL", 0, "Insufficient data for exhaustion check"

    if pd.isna(vol_ratio):
        vol_ratio = 1.0

    ema_dist_pct = (close - ema_21) / ema_21 * 100 if ema_21 else 0

    # Exhaustion SHORT: price far above EMA21 + RSI overbought
    if ema_dist_pct > EXHAUSTION_EMA_DISTANCE_PCT and rsi > EXHAUSTION_RSI_OB:
        # Bonus: MACD histogram declining (momentum fading)
        macd_fading = False
        if macd_hist is not None and not pd.isna(macd_hist) and len(df) >= 3:
            prev_hist = df.iloc[-2].get("macd_hist")
            if prev_hist is not None and not pd.isna(prev_hist):
                macd_fading = macd_hist < prev_hist

        dist_score = min(30, int((ema_dist_pct - EXHAUSTION_EMA_DISTANCE_PCT) * 10))
        rsi_score = min(30, int((rsi - EXHAUSTION_RSI_OB) * 3))
        fade_bonus = 15 if macd_fading else 0
        vol_bonus = min(10, int((vol_ratio - 1.0) * 10)) if vol_ratio >= 1.0 else 0
        strength = max(1, min(100, EXHAUSTION_STRENGTH_BASE + dist_score + rsi_score + fade_bonus + vol_bonus))

        parts = [f"Exhaustion SHORT: price {ema_dist_pct:+.1f}% from EMA21, RSI={rsi:.0f}"]
        if macd_fading:
            parts.append("MACD fading")
        return "SHORT", strength, ", ".join(parts)

    # Exhaustion LONG: price far below EMA21 + RSI oversold
    if ema_dist_pct < -EXHAUSTION_EMA_DISTANCE_PCT and rsi < EXHAUSTION_RSI_OS:
        macd_rising = False
        if macd_hist is not None and not pd.isna(macd_hist) and len(df) >= 3:
            prev_hist = df.iloc[-2].get("macd_hist")
            if prev_hist is not None and not pd.isna(prev_hist):
                macd_rising = macd_hist > prev_hist

        dist_score = min(30, int((abs(ema_dist_pct) - EXHAUSTION_EMA_DISTANCE_PCT) * 10))
        rsi_score = min(30, int((EXHAUSTION_RSI_OS - rsi) * 3))
        fade_bonus = 15 if macd_rising else 0
        vol_bonus = min(10, int((vol_ratio - 1.0) * 10)) if vol_ratio >= 1.0 else 0
        strength = max(1, min(100, EXHAUSTION_STRENGTH_BASE + dist_score + rsi_score + fade_bonus + vol_bonus))

        parts = [f"Exhaustion LONG: price {ema_dist_pct:+.1f}% from EMA21, RSI={rsi:.0f}"]
        if macd_rising:
            parts.append("MACD rising")
        return "LONG", strength, ", ".join(parts)

    return "NEUTRAL", 0, "No exhaustion conditions"


def evaluate_signals(df, prev_regime=None, timeframe=None, coin=None,
                     market_context=None):
    """Route to appropriate sub-strategy based on timeframe, regime, and coin.

    Args:
        df: DataFrame with all indicators added.
        prev_regime: previous regime string for hysteresis (None = no hysteresis).
        timeframe: candle timeframe string (e.g. "5m", "1h"). Short TFs use
                   volatility window detection; longer TFs use regime-based strategy.
        coin: coin symbol (e.g. "ZEC"). Used to check per-coin strategy overrides.
        market_context: MarketContext object with external indicators (optional).

    Returns dict with signal, strength, regime, indicators, stop_loss, and reason.
    """
    regime_info = detect_regime(df, prev_regime=prev_regime)
    latest = df.iloc[-1]
    close = latest["close"]
    atr = latest.get("atr", None)

    is_short_tf = timeframe in SHORT_TIMEFRAMES if timeframe else False

    # Check per-coin strategy override
    coin_strategy = "DEFAULT"
    if coin:
        coin_cfg = COIN_PARAMS.get(coin.upper(), {})
        coin_strategy = coin_cfg.get("STRATEGY", "DEFAULT")

    # Check short TF strategy override
    short_tf_strategy = "DEFAULT"
    if coin:
        coin_cfg = COIN_PARAMS.get(coin.upper(), {})
        short_tf_strategy = coin_cfg.get("SHORT_TF_STRATEGY", "DEFAULT")

    if is_short_tf:
        if short_tf_strategy == "BB_RSI":
            signal, strength, reason = evaluate_ranging_signal(df)
            # Trend filter: block counter-trend signals
            if signal != "NEUTRAL" and coin and timeframe:
                trend_dir, _ = check_higher_tf_trend(coin, timeframe)
                if signal == "LONG" and trend_dir == "BEARISH":
                    signal, strength, reason = "NEUTRAL", 0, \
                        f"BB+RSI LONG blocked — higher TF trend is BEARISH"
                elif signal == "SHORT" and trend_dir == "BULLISH":
                    signal, strength, reason = "NEUTRAL", 0, \
                        f"BB+RSI SHORT blocked — higher TF trend is BULLISH"
        elif VOL_REQUIRE_TRENDING and regime_info["regime"] != "TRENDING":
            signal, strength, reason = "NEUTRAL", 0, "Ranging regime — short TF blocked"
        else:
            signal, strength, reason = evaluate_short_tf_signal(df, coin=coin, timeframe=timeframe)
    elif coin_strategy == "BB_RSI":
        signal, strength, reason = evaluate_ranging_signal(df)
    elif regime_info["regime"] == "TRENDING":
        signal, strength, reason = evaluate_trending_signal(df)
        # If trending returned NEUTRAL (e.g. not enough confirms), try exhaustion
        if signal == "NEUTRAL":
            # Widen exhaustion thresholds during squeeze (don't top-call a squeeze)
            squeeze_active = (market_context is not None and coin
                              and market_context.is_short_squeeze(coin))
            if squeeze_active:
                import adaptive_strategy.config as _cfg
                orig_dist = _cfg.EXHAUSTION_EMA_DISTANCE_PCT
                mult = get_coin_param(coin, "SQUEEZE_EXHAUSTION_DISTANCE_MULT")
                _cfg.EXHAUSTION_EMA_DISTANCE_PCT = orig_dist * mult
            signal, strength, reason = evaluate_exhaustion_signal(df)
            if squeeze_active:
                _cfg.EXHAUSTION_EMA_DISTANCE_PCT = orig_dist
    else:
        # Ranging regime — try exhaustion before giving up
        # Widen exhaustion thresholds during squeeze
        squeeze_active = (market_context is not None and coin
                          and market_context.is_short_squeeze(coin))
        if squeeze_active:
            import adaptive_strategy.config as _cfg
            orig_dist = _cfg.EXHAUSTION_EMA_DISTANCE_PCT
            mult = get_coin_param(coin, "SQUEEZE_EXHAUSTION_DISTANCE_MULT")
            _cfg.EXHAUSTION_EMA_DISTANCE_PCT = orig_dist * mult
        signal, strength, reason = evaluate_exhaustion_signal(df)
        if squeeze_active:
            _cfg.EXHAUSTION_EMA_DISTANCE_PCT = orig_dist
        if signal == "NEUTRAL":
            signal, strength, reason = "NEUTRAL", 0, "Ranging regime — waiting for trend"

    # Detect squeeze for TP scaling and result flag
    squeeze_active = (market_context is not None and coin
                      and market_context.is_short_squeeze(coin))

    # ATR-based stop loss and take profit
    stop_loss = None
    take_profit = None
    if atr is not None and not pd.isna(atr) and signal != "NEUTRAL":
        if is_short_tf and coin:
            atr_mult = get_coin_param(coin, "VOL_ATR_MULTIPLIER", timeframe)
            tp_ratio = get_coin_param(coin, "VOL_TAKE_PROFIT_RR", timeframe)
        elif is_short_tf:
            atr_mult = VOL_ATR_MULTIPLIER
            tp_ratio = VOL_TAKE_PROFIT_RR
        else:
            atr_mult = ATR_MULTIPLIER
            # Scale TP by signal strength (weak=1.2:1, medium=1.8:1, strong=2.5:1)
            if strength < 50:
                tp_ratio = TAKE_PROFIT_MIN_RR
            elif strength >= 80:
                tp_ratio = TAKE_PROFIT_MAX_RR
            else:
                # Linear interpolation: 50-79 → 1.2 to 2.5
                tp_ratio = TAKE_PROFIT_MIN_RR + (TAKE_PROFIT_MAX_RR - TAKE_PROFIT_MIN_RR) * (strength - 50) / 30
        # Widen TP during squeeze for LONG signals (let winners run)
        if squeeze_active and signal == "LONG":
            tp_ratio *= get_coin_param(coin, "SQUEEZE_TP_MULTIPLIER")
        risk = atr * atr_mult
        if signal == "LONG":
            stop_loss = close - risk
            take_profit = close + risk * tp_ratio
        elif signal == "SHORT":
            stop_loss = close + risk
            take_profit = close - risk * tp_ratio

    # Apply market context strength adjustment (pass coin for squeeze logic)
    market_adj = 0
    if market_context is not None and signal != "NEUTRAL":
        market_adj = market_context.strength_adjustment(signal, coin=coin)
        if market_adj != 0:
            strength = max(1, min(100, strength + market_adj))
            reason += f" | mkt_adj={market_adj:+d}"

    result = {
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
        "squeeze_active": squeeze_active,
    }

    if market_context is not None:
        result["market_context"] = market_context.to_dict()
        result["market_context"]["strength_adj"] = market_adj

    # BTC regime filter for ZEC — ZEC is highly correlated with BTC (~0.80)
    # Only allow ZEC LONG when BTC is also bullish; only allow ZEC SHORT when BTC is bearish
    if coin and coin.upper() == "ZEC" and result["signal"] in ("LONG", "SHORT"):
        try:
            from binance_data.data_fetcher import fetch_klines as _fetch
            from .indicators import add_all_emas as _add_emas
            btc_df = _fetch("BTC", timeframe, limit=50)
            if not btc_df.empty:
                btc_df = _add_emas(btc_df)
                btc_latest = btc_df.iloc[-1]
                btc_bullish = btc_latest.get("ema_8", 0) > btc_latest.get("ema_21", 0)
                if result["signal"] == "LONG" and not btc_bullish:
                    result["reason"] += " [BLOCKED: BTC bearish — ZEC LONG filtered]"
                    result["signal"] = "NEUTRAL"
                    result["strength"] = 0
                elif result["signal"] == "SHORT" and btc_bullish:
                    result["reason"] += " [BLOCKED: BTC bullish — ZEC SHORT filtered]"
                    result["signal"] = "NEUTRAL"
                    result["strength"] = 0
        except Exception:
            pass  # BTC filter is optional, don't crash ZEC signals

    return result


def check_caution_exit(df, position_direction):
    """Check if an open position should trigger a CAUTION exit alert.

    This warns manual traders when conditions are turning against their position,
    BEFORE full exhaustion triggers. Useful for tightening stops or taking profit.

    Args:
        df: DataFrame with indicators.
        position_direction: "LONG" or "SHORT" — the open position direction.

    Returns:
        (caution: bool, level: str, reason: str)
        level: "WARNING" (early signs) or "DANGER" (strongly consider exiting)
    """
    latest = df.iloc[-1]
    close = latest["close"]
    ema_21 = latest.get("ema_21")
    rsi = latest.get("rsi")
    macd_hist = latest.get("macd_hist")

    if any(v is None or pd.isna(v) for v in [ema_21, rsi]):
        return False, "", ""

    ema_dist_pct = (close - ema_21) / ema_21 * 100 if ema_21 else 0

    # Check MACD momentum fading (histogram declining for longs, rising for shorts)
    macd_fading = False
    if macd_hist is not None and not pd.isna(macd_hist) and len(df) >= 3:
        prev_hist = df.iloc[-2].get("macd_hist")
        if prev_hist is not None and not pd.isna(prev_hist):
            if position_direction == "LONG":
                macd_fading = macd_hist < prev_hist  # momentum declining
            else:
                macd_fading = macd_hist > prev_hist  # momentum rising (bad for shorts)

    reasons = []

    if position_direction == "LONG":
        # DANGER: price extended + RSI overbought
        if ema_dist_pct > CAUTION_EMA_DISTANCE_PCT and rsi > CAUTION_RSI_OB:
            reasons.append(f"Price {ema_dist_pct:+.1f}% above EMA21, RSI={rsi:.0f}")
            if macd_fading:
                reasons.append("MACD momentum fading")
            level = "DANGER" if ema_dist_pct > EXHAUSTION_EMA_DISTANCE_PCT else "WARNING"
            return True, level, " | ".join(reasons)

        # WARNING: RSI overbought + MACD fading (even without price extension)
        if rsi > EXHAUSTION_RSI_OB and macd_fading:
            reasons.append(f"RSI={rsi:.0f} overbought + MACD fading")
            return True, "WARNING", " | ".join(reasons)

    elif position_direction == "SHORT":
        # DANGER: price extended below + RSI oversold
        if ema_dist_pct < -CAUTION_EMA_DISTANCE_PCT and rsi < CAUTION_RSI_OS:
            reasons.append(f"Price {ema_dist_pct:+.1f}% below EMA21, RSI={rsi:.0f}")
            if macd_fading:
                reasons.append("MACD momentum rising")
            level = "DANGER" if abs(ema_dist_pct) > EXHAUSTION_EMA_DISTANCE_PCT else "WARNING"
            return True, level, " | ".join(reasons)

        if rsi < EXHAUSTION_RSI_OS and macd_fading:
            reasons.append(f"RSI={rsi:.0f} oversold + MACD rising")
            return True, "WARNING", " | ".join(reasons)

    return False, "", ""


def check_late_entry(df, signal_direction):
    """Check if a new entry signal is a "late entry" — price already extended.

    Returns:
        (is_late: bool, distance_pct: float, reason: str)
    """
    latest = df.iloc[-1]
    close = latest["close"]
    ema_21 = latest.get("ema_21")

    if ema_21 is None or pd.isna(ema_21) or ema_21 == 0:
        return False, 0, ""

    ema_dist_pct = (close - ema_21) / ema_21 * 100

    if signal_direction == "LONG" and ema_dist_pct > LATE_ENTRY_EMA_DISTANCE_PCT:
        return True, ema_dist_pct, f"LATE ENTRY: price already {ema_dist_pct:.1f}% above EMA21"

    if signal_direction == "SHORT" and ema_dist_pct < -LATE_ENTRY_EMA_DISTANCE_PCT:
        return True, abs(ema_dist_pct), f"LATE ENTRY: price already {abs(ema_dist_pct):.1f}% below EMA21"

    return False, abs(ema_dist_pct), ""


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
                if n_confirms >= MIN_CONFIRMS_TRENDING:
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
                if n_confirms >= MIN_CONFIRMS_TRENDING:
                    signal = "SHORT"
                    ema_gap = abs(ema_8 - ema_21) / close * 100 if close else 0
                    tier_bonus = {1: 10, 2: 25, 3: 45}[n_confirms]
                    strength = min(100, max(1, int(ema_gap * 3 + tier_bonus)))
        else:
            # Ranging regime — skip (historically loses money)
            pass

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


def evaluate_multi_timeframe_signal(tf_data, coin=None, prev_regime=None):
    """Evaluate signal based on multi-timeframe confluence analysis.

    Strategy:
    - 4h: Primary trend direction (must align)
    - 1h: Intermediate trend confirmation
    - 15m: Entry timing and precision

    Signal fires ONLY when timeframes align in the same direction.

    Args:
        tf_data: dict mapping timeframe -> DataFrame with indicators
                 e.g. {"15m": df_15m, "1h": df_1h, "4h": df_4h}
        coin: coin symbol for per-coin config
        prev_regime: previous regime for hysteresis

    Returns:
        dict with signal, strength, regime, confluence info, and reason
    """
    # Analyze each timeframe independently
    signals = {}
    for tf, df in tf_data.items():
        result = evaluate_signals(df, prev_regime=prev_regime, timeframe=tf, coin=coin)
        signals[tf] = result

    # Use 4h for regime detection (primary trend)
    regime_info = detect_regime(tf_data["4h"], prev_regime=prev_regime)
    regime = regime_info["regime"]
    adx = regime_info["adx"]

    # Get latest price from 15m (most recent)
    latest_15m = tf_data["15m"].iloc[-1]
    close = latest_15m["close"]
    # Use 1h ATR for stop/TP sizing — 15m ATR is too tight for multi-TF positions,
    # 4h ATR is too wide. 1h is a balanced middle ground.
    latest_1h = tf_data["1h"].iloc[-1]
    atr = latest_1h.get("atr", None)

    # Multi-timeframe confluence logic
    sig_4h = signals["4h"]["signal"]
    sig_1h = signals["1h"]["signal"]
    sig_15m = signals["15m"]["signal"]

    str_4h = signals["4h"]["strength"]
    str_1h = signals["1h"]["strength"]
    str_15m = signals["15m"]["strength"]

    # Build confluence map for display
    confluence = {
        "15m": sig_15m,
        "1h": sig_1h,
        "4h": sig_4h,
    }

    # Confluence scoring: all timeframes must agree on direction
    final_signal = "NEUTRAL"
    final_strength = 0
    reason_parts = []

    # Check for LONG confluence
    if sig_4h == "LONG" and sig_1h == "LONG" and sig_15m == "LONG":
        final_signal = "LONG"
        # Strength: weighted average (4h=40%, 1h=30%, 15m=30%)
        final_strength = int(str_4h * 0.4 + str_1h * 0.3 + str_15m * 0.3)
        reason_parts.append("✓ ALL timeframes LONG")
        reason_parts.append(f"4h:{str_4h} 1h:{str_1h} 15m:{str_15m}")

    # Check for SHORT confluence
    elif sig_4h == "SHORT" and sig_1h == "SHORT" and sig_15m == "SHORT":
        final_signal = "SHORT"
        final_strength = int(str_4h * 0.4 + str_1h * 0.3 + str_15m * 0.3)
        reason_parts.append("✓ ALL timeframes SHORT")
        reason_parts.append(f"4h:{str_4h} 1h:{str_1h} 15m:{str_15m}")

    # Partial confluence (2/3) - weaker signal
    elif sig_4h == "LONG" and sig_1h == "LONG" and sig_15m == "NEUTRAL":
        final_signal = "LONG"
        final_strength = int((str_4h * 0.5 + str_1h * 0.5) * 0.7)  # 70% strength
        reason_parts.append("⚠ Partial confluence: 4h+1h LONG, 15m NEUTRAL")

    elif sig_4h == "SHORT" and sig_1h == "SHORT" and sig_15m == "NEUTRAL":
        final_signal = "SHORT"
        final_strength = int((str_4h * 0.5 + str_1h * 0.5) * 0.7)
        reason_parts.append("⚠ Partial confluence: 4h+1h SHORT, 15m NEUTRAL")

    # No confluence - conflicting signals
    else:
        final_signal = "NEUTRAL"
        final_strength = 0
        conflicts = []
        if sig_4h != "NEUTRAL":
            conflicts.append(f"4h:{sig_4h}")
        if sig_1h != "NEUTRAL":
            conflicts.append(f"1h:{sig_1h}")
        if sig_15m != "NEUTRAL":
            conflicts.append(f"15m:{sig_15m}")

        if conflicts:
            reason_parts.append(f"✗ Conflicting signals: {' vs '.join(conflicts)}")
        else:
            reason_parts.append("No signals across timeframes")

    # ATR-based stop loss and take profit (from 15m for precision)
    stop_loss = None
    take_profit = None
    if atr is not None and not pd.isna(atr) and final_signal != "NEUTRAL":
        atr_mult = ATR_MULTIPLIER

        # Scale TP by signal strength
        if final_strength < 50:
            tp_ratio = TAKE_PROFIT_MIN_RR
        elif final_strength >= 80:
            tp_ratio = TAKE_PROFIT_MAX_RR
        else:
            tp_ratio = TAKE_PROFIT_MIN_RR + (TAKE_PROFIT_MAX_RR - TAKE_PROFIT_MIN_RR) * (final_strength - 50) / 30

        risk = atr * atr_mult
        if final_signal == "LONG":
            stop_loss = close - risk
            take_profit = close + risk * tp_ratio
        elif final_signal == "SHORT":
            stop_loss = close + risk
            take_profit = close - risk * tp_ratio

    # Compile indicators from 1h timeframe (balanced view)
    indicators_1h = signals["1h"].get("indicators", {})

    result = {
        "signal": final_signal,
        "strength": final_strength,
        "regime": regime,
        "adx": adx,
        "close": close,
        "stop_loss": stop_loss,
        "take_profit": take_profit,
        "confluence": confluence,
        "timeframe_signals": {
            "15m": {"signal": sig_15m, "strength": str_15m, "reason": signals["15m"]["reason"]},
            "1h": {"signal": sig_1h, "strength": str_1h, "reason": signals["1h"]["reason"]},
            "4h": {"signal": sig_4h, "strength": str_4h, "reason": signals["4h"]["reason"]},
        },
        "indicators": {
            "ema_8": indicators_1h.get("ema_8", None),
            "ema_21": indicators_1h.get("ema_21", None),
            "ema_55": indicators_1h.get("ema_55", None),
            "macd_diff": indicators_1h.get("macd_diff", None),
            "rsi": indicators_1h.get("rsi", None),
            "bb_upper": indicators_1h.get("bb_upper", None),
            "bb_lower": indicators_1h.get("bb_lower", None),
            "supertrend": indicators_1h.get("supertrend", None),
            "atr": atr,
            "volume_ratio": latest_15m.get("volume_ratio", None),
            "atr_ratio": latest_15m.get("atr_ratio", None),
            "candle_body_pct": latest_15m.get("candle_body_pct", None),
        },
        "reason": " | ".join(reason_parts),
        "squeeze_active": False,  # Not implemented for multi-TF yet
    }

    return result
