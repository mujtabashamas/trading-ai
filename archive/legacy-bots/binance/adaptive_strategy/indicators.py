import pandas as pd
import ta
from .config import (
    ADX_PERIOD, MACD_FAST, MACD_SLOW, MACD_SIGNAL,
    EMA_FAST, EMA_SLOW, EMA_TREND,
    SUPERTREND_PERIOD, SUPERTREND_MULTIPLIER,
    ATR_PERIOD, BB_PERIOD, BB_STD_DEV,
    RSI_PERIOD, VOLUME_MA_PERIOD,
)


def add_adx(df):
    """Add ADX, DI+, DI- columns."""
    adx = ta.trend.ADXIndicator(
        high=df["high"], low=df["low"], close=df["close"],
        window=ADX_PERIOD,
    )
    df["adx"] = adx.adx()
    df["di_plus"] = adx.adx_pos()
    df["di_minus"] = adx.adx_neg()
    return df


def add_macd(df):
    """Add MACD line, signal line, and histogram columns."""
    macd = ta.trend.MACD(
        close=df["close"],
        window_fast=MACD_FAST, window_slow=MACD_SLOW, window_sign=MACD_SIGNAL,
    )
    df["macd"] = macd.macd()
    df["macd_signal"] = macd.macd_signal()
    df["macd_hist"] = macd.macd_diff()
    return df


def add_ema(df, period, col_name):
    """Add a single EMA column."""
    df[col_name] = ta.trend.EMAIndicator(
        close=df["close"], window=period,
    ).ema_indicator()
    return df


def add_all_emas(df):
    """Add EMA 8, 21, 55 columns."""
    df = add_ema(df, EMA_FAST, "ema_8")
    df = add_ema(df, EMA_SLOW, "ema_21")
    df = add_ema(df, EMA_TREND, "ema_55")
    return df


def add_supertrend(df):
    """Add Supertrend indicator (custom implementation using ATR).

    Supertrend uses ATR-based bands around HL2 (midpoint).
    When price closes above upper band -> bullish.
    When price closes below lower band -> bearish.
    """
    period = SUPERTREND_PERIOD
    multiplier = SUPERTREND_MULTIPLIER

    atr = ta.volatility.AverageTrueRange(
        high=df["high"], low=df["low"], close=df["close"],
        window=period,
    ).average_true_range()

    hl2 = (df["high"] + df["low"]) / 2
    upper_basic = hl2 + multiplier * atr
    lower_basic = hl2 - multiplier * atr

    n = len(df)
    supertrend = pd.Series([0.0] * n, index=df.index)
    direction = pd.Series([1] * n, index=df.index)  # 1 = bullish, -1 = bearish

    final_upper = upper_basic.copy()
    final_lower = lower_basic.copy()

    for i in range(1, n):
        if pd.isna(upper_basic.iloc[i]):
            continue

        # Final upper band: if current upper < previous final upper OR
        # previous close > previous final upper, use current; else keep previous
        if final_upper.iloc[i] < final_upper.iloc[i - 1] or \
           df["close"].iloc[i - 1] > final_upper.iloc[i - 1]:
            final_upper.iloc[i] = final_upper.iloc[i]
        else:
            final_upper.iloc[i] = final_upper.iloc[i - 1]

        # Final lower band: if current lower > previous final lower OR
        # previous close < previous final lower, use current; else keep previous
        if final_lower.iloc[i] > final_lower.iloc[i - 1] or \
           df["close"].iloc[i - 1] < final_lower.iloc[i - 1]:
            final_lower.iloc[i] = final_lower.iloc[i]
        else:
            final_lower.iloc[i] = final_lower.iloc[i - 1]

        # Direction
        prev_st = supertrend.iloc[i - 1]
        if prev_st == final_upper.iloc[i - 1]:
            # Was bearish
            if df["close"].iloc[i] <= final_upper.iloc[i]:
                supertrend.iloc[i] = final_upper.iloc[i]
                direction.iloc[i] = -1
            else:
                supertrend.iloc[i] = final_lower.iloc[i]
                direction.iloc[i] = 1
        else:
            # Was bullish
            if df["close"].iloc[i] >= final_lower.iloc[i]:
                supertrend.iloc[i] = final_lower.iloc[i]
                direction.iloc[i] = 1
            else:
                supertrend.iloc[i] = final_upper.iloc[i]
                direction.iloc[i] = -1

    df["supertrend"] = supertrend
    df["supertrend_dir"] = direction  # 1=bullish, -1=bearish
    return df


def add_atr(df):
    """Add ATR column for stop loss calculation."""
    df["atr"] = ta.volatility.AverageTrueRange(
        high=df["high"], low=df["low"], close=df["close"],
        window=ATR_PERIOD,
    ).average_true_range()
    return df


def add_bollinger_bands(df):
    """Add Bollinger Bands (upper, middle, lower) with wider std dev for ZEC."""
    bb = ta.volatility.BollingerBands(
        close=df["close"], window=BB_PERIOD, window_dev=BB_STD_DEV,
    )
    df["bb_upper"] = bb.bollinger_hband()
    df["bb_middle"] = bb.bollinger_mavg()
    df["bb_lower"] = bb.bollinger_lband()
    return df


def add_rsi(df):
    """Add RSI column."""
    df["rsi"] = ta.momentum.RSIIndicator(
        close=df["close"], window=RSI_PERIOD,
    ).rsi()
    return df


def add_volume_ma(df):
    """Add volume moving average and volume ratio columns."""
    df["volume_ma"] = df["volume"].rolling(window=VOLUME_MA_PERIOD).mean()
    df["volume_ratio"] = df["volume"] / df["volume_ma"]
    return df


def add_vwap(df):
    """Add VWAP (Volume-Weighted Average Price).

    Computed cumulatively from start of dataframe (acts as a daily-reset proxy).
    Price above VWAP = bullish bias. Price below = bearish bias.
    """
    typical_price = (df["high"] + df["low"] + df["close"]) / 3
    df["vwap"] = (typical_price * df["volume"]).cumsum() / df["volume"].cumsum()
    return df


def add_volatility_indicators(df):
    """Add volatility spike detection indicators.

    Requires ATR, BB, and volume_ratio columns to already exist.
    """
    # ATR ratio: current ATR vs 20-period SMA of ATR
    # > 1.3 = expanding, > 1.6 = strong spike
    df["atr_sma"] = df["atr"].rolling(window=20).mean()
    df["atr_ratio"] = df["atr"] / df["atr_sma"]

    # BB width as % of middle band
    df["bb_width_pct"] = (df["bb_upper"] - df["bb_lower"]) / df["bb_middle"] * 100

    # BB width expansion ratio vs its 20-bar SMA
    df["bb_width_sma"] = df["bb_width_pct"].rolling(window=20).mean()
    df["bb_width_ratio"] = df["bb_width_pct"] / df["bb_width_sma"]

    # Candle body % — directional conviction of the current candle
    df["candle_body_pct"] = abs(df["close"] - df["open"]) / df["close"] * 100

    return df


def add_all_indicators(df):
    """Add all indicators needed for the adaptive strategy."""
    df = add_adx(df)
    df = add_macd(df)
    df = add_all_emas(df)
    df = add_supertrend(df)
    df = add_atr(df)
    df = add_bollinger_bands(df)
    df = add_rsi(df)
    df = add_volume_ma(df)
    df = add_vwap(df)
    df = add_volatility_indicators(df)
    return df
