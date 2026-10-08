import pandas as pd
import numpy as np
from adaptive_strategy.indicators import (
    add_adx, add_macd, add_ema, add_all_emas,
    add_supertrend, add_atr, add_bollinger_bands,
    add_rsi, add_volume_ma, add_all_indicators,
)


def _make_ohlcv_df(n=100, seed=42):
    """Helper: create a realistic OHLCV DataFrame."""
    np.random.seed(seed)
    base = 230.0
    changes = np.random.normal(0, 2, n)
    close = base + np.cumsum(changes)
    high = close + np.abs(np.random.normal(1, 0.5, n))
    low = close - np.abs(np.random.normal(1, 0.5, n))
    open_ = close + np.random.normal(0, 0.5, n)
    volume = np.random.uniform(50, 500, n)

    return pd.DataFrame({
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
    })


def test_add_adx_columns():
    df = _make_ohlcv_df()
    result = add_adx(df)
    assert "adx" in result.columns
    assert "di_plus" in result.columns
    assert "di_minus" in result.columns


def test_adx_range():
    df = _make_ohlcv_df()
    result = add_adx(df)
    valid = result["adx"].dropna()
    assert (valid >= 0).all()
    assert (valid <= 100).all()


def test_add_macd_columns():
    df = _make_ohlcv_df()
    result = add_macd(df)
    assert "macd" in result.columns
    assert "macd_signal" in result.columns
    assert "macd_hist" in result.columns


def test_add_ema_single():
    df = _make_ohlcv_df()
    result = add_ema(df, 8, "ema_test")
    assert "ema_test" in result.columns
    valid = result["ema_test"].dropna()
    assert len(valid) > 0


def test_add_all_emas():
    df = _make_ohlcv_df()
    result = add_all_emas(df)
    assert "ema_8" in result.columns
    assert "ema_21" in result.columns
    assert "ema_55" in result.columns


def test_ema_ordering():
    """Fast EMA should track price more closely (less lag)."""
    prices = [100 + i * 1.0 for i in range(100)]
    df = pd.DataFrame({
        "open": prices, "high": prices, "low": prices,
        "close": prices, "volume": [100.0] * 100,
    })
    result = add_all_emas(df)
    last = result.iloc[-1]
    # In uptrend, fast EMA > slow EMA > trend EMA
    assert last["ema_8"] > last["ema_21"] > last["ema_55"]


def test_add_supertrend_columns():
    df = _make_ohlcv_df()
    result = add_supertrend(df)
    assert "supertrend" in result.columns
    assert "supertrend_dir" in result.columns


def test_supertrend_direction_values():
    df = _make_ohlcv_df()
    result = add_supertrend(df)
    valid = result["supertrend_dir"].dropna()
    assert set(valid.unique()).issubset({1, -1})


def test_add_atr_column():
    df = _make_ohlcv_df()
    result = add_atr(df)
    assert "atr" in result.columns
    valid = result["atr"].dropna()
    assert (valid >= 0).all()
    # After warmup period, ATR should be positive
    assert result["atr"].iloc[-1] > 0


def test_add_bollinger_bands():
    df = _make_ohlcv_df()
    result = add_bollinger_bands(df)
    assert "bb_upper" in result.columns
    assert "bb_middle" in result.columns
    assert "bb_lower" in result.columns


def test_bollinger_bands_ordering():
    df = _make_ohlcv_df()
    result = add_bollinger_bands(df)
    last = result.iloc[-1]
    assert last["bb_upper"] > last["bb_middle"] > last["bb_lower"]


def test_add_rsi():
    df = _make_ohlcv_df()
    result = add_rsi(df)
    assert "rsi" in result.columns
    valid = result["rsi"].dropna()
    assert (valid >= 0).all()
    assert (valid <= 100).all()


def test_rsi_oversold_for_falling():
    prices = [300 - i * 2.0 for i in range(100)]
    df = pd.DataFrame({
        "open": prices, "high": prices, "low": prices,
        "close": prices, "volume": [100.0] * 100,
    })
    result = add_rsi(df)
    assert result.iloc[-1]["rsi"] < 30


def test_rsi_overbought_for_rising():
    prices = [100 + i * 2.0 for i in range(100)]
    df = pd.DataFrame({
        "open": prices, "high": prices, "low": prices,
        "close": prices, "volume": [100.0] * 100,
    })
    result = add_rsi(df)
    assert result.iloc[-1]["rsi"] > 70


def test_add_volume_ma():
    df = _make_ohlcv_df()
    result = add_volume_ma(df)
    assert "volume_ma" in result.columns
    assert "volume_ratio" in result.columns


def test_volume_ratio_around_one():
    """With uniform volume, ratio should be ~1.0."""
    df = pd.DataFrame({
        "open": [100.0] * 50, "high": [101.0] * 50,
        "low": [99.0] * 50, "close": [100.0] * 50,
        "volume": [200.0] * 50,
    })
    result = add_volume_ma(df)
    last_ratio = result.iloc[-1]["volume_ratio"]
    assert abs(last_ratio - 1.0) < 0.01


def test_add_all_indicators():
    df = _make_ohlcv_df()
    result = add_all_indicators(df)
    expected_cols = [
        "adx", "di_plus", "di_minus",
        "macd", "macd_signal", "macd_hist",
        "ema_8", "ema_21", "ema_55",
        "supertrend", "supertrend_dir",
        "atr",
        "bb_upper", "bb_middle", "bb_lower",
        "rsi",
        "volume_ma", "volume_ratio",
    ]
    for col in expected_cols:
        assert col in result.columns, f"Missing column: {col}"
