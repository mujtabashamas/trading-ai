import pandas as pd
import numpy as np
from unittest.mock import patch, MagicMock
from adaptive_strategy.backtest import (
    fetch_historical_klines, BacktestEngine,
)


def _make_backtest_df(n=200, trend="up"):
    """Create a DataFrame suitable for backtesting."""
    np.random.seed(42)
    if trend == "up":
        base_prices = [200 + i * 0.5 + np.random.normal(0, 1) for i in range(n)]
    elif trend == "down":
        base_prices = [300 - i * 0.5 + np.random.normal(0, 1) for i in range(n)]
    else:
        base_prices = [230 + np.random.normal(0, 3) for _ in range(n)]

    close = np.array(base_prices)
    high = close + np.abs(np.random.normal(1, 0.5, n))
    low = close - np.abs(np.random.normal(1, 0.5, n))

    df = pd.DataFrame({
        "open": close + np.random.normal(0, 0.3, n),
        "high": high,
        "low": low,
        "close": close,
        "volume": np.random.uniform(100, 500, n),
        "open_time": pd.date_range("2025-10-01", periods=n, freq="h"),
        "close_time": pd.date_range("2025-10-01", periods=n, freq="h") + pd.Timedelta(hours=1),
    })
    return df


def test_backtest_engine_runs():
    """BacktestEngine should run without errors."""
    df = _make_backtest_df(200)
    engine = BacktestEngine(df)
    result = engine.run()
    assert "stats" in result
    assert "trades" in result
    assert "equity_curve" in result


def test_backtest_result_stats():
    """Result should contain all expected stat keys."""
    df = _make_backtest_df(200)
    engine = BacktestEngine(df)
    result = engine.run()
    stats = result["stats"]
    expected_keys = {
        "initial_capital", "final_capital", "total_pnl",
        "total_return_pct", "total_trades", "win_rate",
        "avg_win", "avg_loss", "max_drawdown_pct",
        "profit_factor", "sharpe_ratio",
    }
    assert expected_keys.issubset(set(stats.keys()))


def test_backtest_initial_capital():
    """Initial capital should match config."""
    df = _make_backtest_df(200)
    engine = BacktestEngine(df, initial_capital=5000)
    result = engine.run()
    assert result["stats"]["initial_capital"] == 5000


def test_backtest_trades_have_required_fields():
    """Each trade should have required fields."""
    df = _make_backtest_df(200, trend="up")
    engine = BacktestEngine(df)
    result = engine.run()
    if result["trades"]:
        trade = result["trades"][0]
        required = {"direction", "regime", "entry_time", "entry_price",
                     "exit_time", "exit_price", "size", "pnl", "exit_reason"}
        assert required.issubset(set(trade.keys()))


def test_backtest_exit_reasons():
    """Trade exit reasons should be valid."""
    df = _make_backtest_df(200)
    engine = BacktestEngine(df)
    result = engine.run()
    valid_reasons = {"STOP_LOSS", "SIGNAL_REVERSE", "REGIME_CHANGE", "END_OF_DATA"}
    for trade in result["trades"]:
        assert trade["exit_reason"] in valid_reasons


def test_backtest_equity_curve():
    """Equity curve should have entries."""
    df = _make_backtest_df(200)
    engine = BacktestEngine(df)
    result = engine.run()
    assert len(result["equity_curve"]) > 0
    for entry in result["equity_curve"]:
        assert "time" in entry
        assert "equity" in entry


def test_backtest_max_drawdown_non_negative():
    """Max drawdown should be non-negative."""
    df = _make_backtest_df(200)
    engine = BacktestEngine(df)
    result = engine.run()
    assert result["stats"]["max_drawdown_pct"] >= 0


def test_backtest_empty_df():
    """Small DataFrame should return zero or some trades."""
    df = _make_backtest_df(70)  # Just barely enough for warmup
    engine = BacktestEngine(df)
    result = engine.run()
    assert result["stats"]["total_trades"] >= 0  # May or may not have trades


def test_backtest_dates():
    """Result should include start and end dates."""
    df = _make_backtest_df(200)
    engine = BacktestEngine(df)
    result = engine.run()
    assert "start_date" in result
    assert "end_date" in result


@patch("adaptive_strategy.backtest.requests.post")
def test_fetch_historical_klines(mock_post):
    """fetch_historical_klines should handle paginated HL responses."""
    kline = {
        "t": 1700000000000,
        "T": 1700003599999,
        "o": "240.00",
        "h": "245.00",
        "l": "238.00",
        "c": "242.00",
        "v": "100.5",
        "n": 150,
        "i": "1h",
        "s": "ZEC",
    }
    mock_resp = MagicMock()
    mock_resp.json.return_value = [kline]
    mock_resp.raise_for_status = MagicMock()
    mock_post.return_value = mock_resp

    df = fetch_historical_klines(
        "ZEC", "1h",
        start_time=1700000000000,
        end_time=1700100000000,
    )
    assert isinstance(df, pd.DataFrame)
    assert len(df) >= 1
    assert df.iloc[0]["close"] == 242.00

    # Verify POST was used with correct payload
    call_kwargs = mock_post.call_args
    payload = call_kwargs.kwargs["json"]
    assert payload["type"] == "candleSnapshot"
    assert payload["req"]["coin"] == "ZEC"


@patch("adaptive_strategy.backtest.requests.post")
def test_fetch_historical_empty_response(mock_post):
    """Should handle empty API response gracefully."""
    mock_resp = MagicMock()
    mock_resp.json.return_value = []
    mock_resp.raise_for_status = MagicMock()
    mock_post.return_value = mock_resp

    df = fetch_historical_klines(
        "ZEC", "1h",
        start_time=1700000000000,
        end_time=1700100000000,
    )
    assert df.empty
