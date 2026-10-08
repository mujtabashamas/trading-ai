import ta
from .config import BB_PERIOD, BB_STD_DEV, RSI_PERIOD


def add_bollinger_bands(df):
    """Add Bollinger Bands (upper, middle, lower) columns to the DataFrame."""
    bb = ta.volatility.BollingerBands(
        close=df["close"], window=BB_PERIOD, window_dev=BB_STD_DEV
    )
    df["bb_upper"] = bb.bollinger_hband()
    df["bb_middle"] = bb.bollinger_mavg()
    df["bb_lower"] = bb.bollinger_lband()
    return df


def add_rsi(df):
    """Add RSI column to the DataFrame."""
    df["rsi"] = ta.momentum.RSIIndicator(
        close=df["close"], window=RSI_PERIOD
    ).rsi()
    return df
