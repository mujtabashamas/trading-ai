import pandas as pd
import numpy as np
from adaptive_strategy.indicators import add_adx
from adaptive_strategy.regime import detect_regime, detect_regime_series
from adaptive_strategy.config import ADX_TRENDING_ENTER, ADX_TRENDING_EXIT


def _make_df_with_adx(n=100, seed=42):
    """Helper: create DataFrame with ADX computed."""
    np.random.seed(seed)
    base = 230.0
    changes = np.random.normal(0, 2, n)
    close = base + np.cumsum(changes)
    high = close + np.abs(np.random.normal(1, 0.5, n))
    low = close - np.abs(np.random.normal(1, 0.5, n))

    df = pd.DataFrame({
        "open": close + np.random.normal(0, 0.5, n),
        "high": high,
        "low": low,
        "close": close,
        "volume": np.random.uniform(50, 500, n),
    })
    df = add_adx(df)
    return df


def test_detect_regime_returns_dict():
    df = _make_df_with_adx()
    result = detect_regime(df)
    assert "regime" in result
    assert "adx" in result
    assert "trend_direction" in result


def test_regime_values():
    df = _make_df_with_adx()
    result = detect_regime(df)
    assert result["regime"] in ("TRENDING", "RANGING")
    assert result["trend_direction"] in ("BULLISH", "BEARISH", "NEUTRAL")


def test_trending_with_strong_trend():
    """Strong uptrend should give TRENDING regime."""
    n = 100
    prices = [100 + i * 3.0 for i in range(n)]
    high = [p + 2.0 for p in prices]
    low = [p - 1.0 for p in prices]
    df = pd.DataFrame({
        "open": prices, "high": high, "low": low,
        "close": prices, "volume": [200.0] * n,
    })
    df = add_adx(df)
    result = detect_regime(df)
    assert result["regime"] == "TRENDING"
    assert result["trend_direction"] == "BULLISH"


def test_ranging_with_flat_market():
    """Flat market should give RANGING regime."""
    np.random.seed(99)
    n = 100
    prices = 230 + np.random.normal(0, 0.5, n)
    high = prices + 0.3
    low = prices - 0.3
    df = pd.DataFrame({
        "open": prices, "high": high, "low": low,
        "close": prices, "volume": [200.0] * n,
    })
    df = add_adx(df)
    result = detect_regime(df)
    assert result["regime"] == "RANGING"


def test_detect_regime_insufficient_data():
    """With NaN ADX values -> RANGING."""
    # Create enough candles for ADXIndicator, but manually set last ADX to NaN
    n = 50
    df = pd.DataFrame({
        "open": [100.0 + i * 0.1 for i in range(n)],
        "high": [102.0 + i * 0.1 for i in range(n)],
        "low": [99.0 + i * 0.1 for i in range(n)],
        "close": [101.0 + i * 0.1 for i in range(n)],
        "volume": [100.0] * n,
    })
    df = add_adx(df)
    # Simulate insufficient data by setting last ADX to NaN
    df.loc[df.index[-1], "adx"] = float("nan")
    result = detect_regime(df)
    assert result["regime"] == "RANGING"
    assert result["adx"] is None


def test_detect_regime_series_adds_columns():
    df = _make_df_with_adx()
    result = detect_regime_series(df)
    assert "regime" in result.columns
    assert "trend_direction" in result.columns


def test_detect_regime_series_values():
    df = _make_df_with_adx()
    result = detect_regime_series(df)
    assert set(result["regime"].unique()).issubset({"TRENDING", "RANGING"})
    assert set(result["trend_direction"].unique()).issubset(
        {"BULLISH", "BEARISH", "NEUTRAL"})


def test_series_matches_single():
    """Series detection should match single detection for last candle."""
    df = _make_df_with_adx()
    single = detect_regime(df)
    df_series = detect_regime_series(df.copy())
    last = df_series.iloc[-1]
    assert last["regime"] == single["regime"]
    assert last["trend_direction"] == single["trend_direction"]


# ===========================================================================
# Hysteresis tests
# ===========================================================================

def _make_df_with_fixed_adx(adx_value, di_plus=20.0, di_minus=15.0):
    """Helper: create a minimal DataFrame with a specific ADX value for testing."""
    df = pd.DataFrame({
        "open": [100.0], "high": [102.0], "low": [98.0],
        "close": [101.0], "volume": [200.0],
        "adx": [adx_value],
        "di_plus": [di_plus],
        "di_minus": [di_minus],
    })
    return df


def test_hysteresis_stays_trending():
    """ADX drops from 40 to 26 (above exit=25): prev=TRENDING stays TRENDING."""
    df = _make_df_with_fixed_adx(26.0)
    result = detect_regime(df, prev_regime="TRENDING")
    assert result["regime"] == "TRENDING"


def test_hysteresis_exits_trending():
    """ADX drops from 40 to 24 (below exit=25): prev=TRENDING flips to RANGING."""
    df = _make_df_with_fixed_adx(24.0)
    result = detect_regime(df, prev_regime="TRENDING")
    assert result["regime"] == "RANGING"


def test_hysteresis_stays_ranging():
    """ADX rises from 20 to 34 (below enter=35): prev=RANGING stays RANGING."""
    df = _make_df_with_fixed_adx(34.0)
    result = detect_regime(df, prev_regime="RANGING")
    assert result["regime"] == "RANGING"


def test_hysteresis_enters_trending():
    """ADX rises from 20 to 36 (above enter=35): prev=RANGING flips to TRENDING."""
    df = _make_df_with_fixed_adx(36.0)
    result = detect_regime(df, prev_regime="RANGING")
    assert result["regime"] == "TRENDING"


def test_no_hysteresis_backward_compat():
    """No prev_regime = old behavior (ADX threshold = 30)."""
    df_above = _make_df_with_fixed_adx(31.0)
    result_above = detect_regime(df_above, prev_regime=None)
    assert result_above["regime"] == "TRENDING"

    df_below = _make_df_with_fixed_adx(29.0)
    result_below = detect_regime(df_below, prev_regime=None)
    assert result_below["regime"] == "RANGING"


def test_hysteresis_at_exact_boundaries():
    """Test exact boundary values for hysteresis."""
    # ADX exactly at exit threshold (25): stays TRENDING (< 25 required to flip)
    df = _make_df_with_fixed_adx(25.0)
    result = detect_regime(df, prev_regime="TRENDING")
    assert result["regime"] == "TRENDING"

    # ADX exactly at enter threshold (35): flips to TRENDING (>= 35)
    df2 = _make_df_with_fixed_adx(35.0)
    result2 = detect_regime(df2, prev_regime="RANGING")
    assert result2["regime"] == "TRENDING"
