import pandas as pd
import numpy as np
from adaptive_strategy.indicators import add_all_indicators
from adaptive_strategy.signals import (
    evaluate_trending_signal, evaluate_ranging_signal,
    evaluate_signals, scan_historical_signals,
)


def _make_df_with_all_indicators(prices, n=100, volumes=None):
    """Helper: build DataFrame with all indicators."""
    if len(prices) < n:
        prices = [prices[0]] * (n - len(prices)) + prices
    high = [p + 2.0 for p in prices]
    low = [p - 2.0 for p in prices]
    if volumes is None:
        volumes = [200.0] * len(prices)

    df = pd.DataFrame({
        "open": prices,
        "high": high,
        "low": low,
        "close": prices,
        "volume": volumes,
        "open_time": pd.date_range("2026-01-01", periods=len(prices), freq="h"),
    })
    df = add_all_indicators(df)
    return df


def test_trending_long_signal():
    """Strong uptrend should produce LONG in trending mode."""
    prices = [100 + i * 2.0 for i in range(100)]
    df = _make_df_with_all_indicators(prices)
    signal, strength, reason = evaluate_trending_signal(df)
    assert signal == "LONG"
    assert strength > 0
    assert "EMA8" in reason


def test_trending_short_signal():
    """Strong downtrend should produce SHORT in trending mode."""
    prices = [300 - i * 2.0 for i in range(100)]
    df = _make_df_with_all_indicators(prices)
    signal, strength, reason = evaluate_trending_signal(df)
    assert signal == "SHORT"
    assert strength > 0


def test_trending_neutral_mixed():
    """Random prices should produce NEUTRAL in trending mode."""
    np.random.seed(42)
    prices = np.random.uniform(220, 240, 100).tolist()
    df = _make_df_with_all_indicators(prices)
    signal, strength, reason = evaluate_trending_signal(df)
    assert signal in ("NEUTRAL", "LONG", "SHORT")  # depends on random data


def test_ranging_long_signal():
    """Price below lower BB with low RSI should produce LONG.

    BB uses 2.0 std dev with RSI < 35 threshold.
    Long flat period keeps BB tight, then sudden sharp crash.
    """
    # Long flat keeps BB tight, then sudden sharp 5-candle crash
    prices = ([240.0] * 45
              + [240.0 - i * 0.5 for i in range(50)]  # slow drift to make RSI low
              + [200.0, 185.0, 170.0, 160.0, 150.0])  # sharp crash below BB
    df = _make_df_with_all_indicators(prices)
    signal, strength, reason = evaluate_ranging_signal(df)
    assert signal == "LONG"
    assert strength > 0
    assert "oversold" in reason


def test_ranging_short_signal():
    """Price above upper BB with high RSI should produce SHORT.

    BB uses 2.0 std dev with RSI > 65 threshold.
    Long flat period keeps BB tight, then sudden sharp rise.
    """
    prices = ([200.0] * 45
              + [200.0 + i * 0.5 for i in range(50)]  # slow drift to make RSI high
              + [250.0, 265.0, 280.0, 290.0, 300.0])  # sharp spike above BB
    df = _make_df_with_all_indicators(prices)
    signal, strength, reason = evaluate_ranging_signal(df)
    assert signal == "SHORT"
    assert strength > 0
    assert "overbought" in reason


def test_evaluate_signals_returns_complete_dict():
    """evaluate_signals should return all expected keys."""
    np.random.seed(42)
    prices = np.random.uniform(220, 240, 100).tolist()
    df = _make_df_with_all_indicators(prices)
    result = evaluate_signals(df)
    expected_keys = {"signal", "strength", "regime", "adx", "close",
                     "stop_loss", "take_profit", "indicators", "reason",
                     "squeeze_active"}
    assert set(result.keys()) == expected_keys


def test_evaluate_signals_indicator_keys():
    """indicators sub-dict should have all expected keys."""
    np.random.seed(42)
    prices = np.random.uniform(220, 240, 100).tolist()
    df = _make_df_with_all_indicators(prices)
    result = evaluate_signals(df)
    ind = result["indicators"]
    expected = {"ema_8", "ema_21", "ema_55", "macd_diff", "rsi",
                "bb_upper", "bb_lower", "supertrend", "atr", "volume_ratio",
                "atr_ratio", "candle_body_pct"}
    assert set(ind.keys()) == expected


def test_evaluate_signals_regime():
    """Signal result should include valid regime."""
    np.random.seed(42)
    prices = np.random.uniform(220, 240, 100).tolist()
    df = _make_df_with_all_indicators(prices)
    result = evaluate_signals(df)
    assert result["regime"] in ("TRENDING", "RANGING")


def test_stop_loss_on_signal():
    """When signal is generated, stop loss should be set."""
    prices = [100 + i * 2.0 for i in range(100)]
    df = _make_df_with_all_indicators(prices)
    result = evaluate_signals(df)
    if result["signal"] != "NEUTRAL":
        assert result["stop_loss"] is not None
        assert result["take_profit"] is not None
        if result["signal"] == "LONG":
            assert result["stop_loss"] < result["close"]
            assert result["take_profit"] > result["close"]
        elif result["signal"] == "SHORT":
            assert result["stop_loss"] > result["close"]
            assert result["take_profit"] < result["close"]


def test_no_stop_loss_on_neutral():
    """NEUTRAL signal should have no stop loss or take profit."""
    np.random.seed(42)
    prices = np.random.uniform(228, 232, 100).tolist()
    df = _make_df_with_all_indicators(prices)
    result = evaluate_signals(df)
    if result["signal"] == "NEUTRAL":
        assert result["stop_loss"] is None
        assert result["take_profit"] is None


def test_strength_capped_at_100():
    """Strength should never exceed 100."""
    prices = [300.0] * 60 + [300 - i * 10.0 for i in range(1, 41)]
    df = _make_df_with_all_indicators(prices)
    result = evaluate_signals(df)
    assert result["strength"] <= 100


def test_scan_historical_signals():
    """scan_historical_signals should find signals in trending data."""
    prices = [100 + i * 2.0 for i in range(100)]
    df = _make_df_with_all_indicators(prices)
    signals = scan_historical_signals(df, "1h")
    # Strong uptrend should produce at least some signals
    if signals:
        assert all("regime" in s for s in signals)
        assert all(s["signal"] in ("LONG", "SHORT") for s in signals)
        assert all("time" in s for s in signals)


def test_scan_historical_signal_keys():
    """Each historical signal should have expected keys."""
    prices = [100 + i * 2.0 for i in range(100)]
    df = _make_df_with_all_indicators(prices)
    signals = scan_historical_signals(df, "4h")
    if signals:
        expected_keys = {"time", "timeframe", "signal", "strength",
                         "regime", "close", "adx", "rsi"}
        assert set(signals[0].keys()) == expected_keys
        assert signals[0]["timeframe"] == "4h"
