import pandas as pd
from adaptive_strategy.display import (
    colorize_signal, colorize_regime, format_price,
    format_adx, format_strength,
    display_adaptive_signals, display_historical_signals,
    display_regime_details, display_backtest_results,
)


def test_colorize_signal_long():
    result = colorize_signal("LONG")
    assert "LONG" in result
    assert "\033[92m" in result  # green


def test_colorize_signal_short():
    result = colorize_signal("SHORT")
    assert "SHORT" in result
    assert "\033[91m" in result  # red


def test_colorize_signal_neutral():
    result = colorize_signal("NEUTRAL")
    assert "NEUTRAL" in result
    assert "\033[93m" in result  # yellow


def test_colorize_regime_trending():
    result = colorize_regime("TRENDING")
    assert "TRENDING" in result
    assert "\033[95m" in result  # magenta


def test_colorize_regime_ranging():
    result = colorize_regime("RANGING")
    assert "RANGING" in result
    assert "\033[96m" in result  # cyan


def test_format_price():
    assert format_price(241.5) == "241.50"
    assert format_price(None) == "N/A"
    assert format_price(0.0) == "0.00"


def test_format_adx():
    result = format_adx(30.0)
    assert "30.0" in result
    assert "\033[95m" in result  # magenta for trending

    result = format_adx(20.0)
    assert result == "20.0"  # no color for ranging

    assert format_adx(None) == "N/A"


def test_format_strength():
    result = format_strength(75)
    assert "75%" in result
    assert "\033[92m" in result  # green for high strength

    result = format_strength(50)
    assert "50%" in result

    result = format_strength(0)
    assert "-" in result


def test_display_adaptive_signals(capsys):
    results = {
        "1h": {
            "signal": "LONG",
            "strength": 65,
            "regime": "TRENDING",
            "adx": 32.5,
            "close": 240.0,
            "stop_loss": 230.0,
            "indicators": {
                "ema_8": 241.0, "ema_21": 238.0, "ema_55": 235.0,
                "macd_diff": 0.5, "rsi": 55.0,
                "bb_upper": 250.0, "bb_lower": 230.0,
                "supertrend": 228.0, "atr": 4.0, "volume_ratio": 1.2,
            },
            "reason": "EMA8>EMA21, MACD bullish, Supertrend bullish",
        }
    }
    display_adaptive_signals(results, "ZECUSDT")
    captured = capsys.readouterr()
    assert "ZECUSDT" in captured.out
    assert "LONG" in captured.out
    assert "TRENDING" in captured.out
    assert "UTC" in captured.out
    assert "PKT" in captured.out


def test_display_regime_details(capsys):
    results = {
        "1h": {
            "signal": "LONG",
            "strength": 65,
            "regime": "TRENDING",
            "adx": 32.5,
            "close": 240.0,
            "stop_loss": 230.0,
            "indicators": {
                "ema_8": 241.0, "ema_21": 238.0, "ema_55": 235.0,
                "macd_diff": 0.5, "rsi": 55.0,
                "bb_upper": 250.0, "bb_lower": 230.0,
                "supertrend": 228.0, "atr": 4.0, "volume_ratio": 1.2,
            },
            "reason": "Test",
        }
    }
    display_regime_details(results, "ZECUSDT")
    captured = capsys.readouterr()
    assert "EMA8" in captured.out
    assert "Supertrend" in captured.out


def test_display_historical_signals(capsys):
    signals = [
        {
            "time": pd.Timestamp("2026-02-07 10:30:00"),
            "timeframe": "1h",
            "signal": "LONG",
            "strength": 45,
            "regime": "RANGING",
            "close": 230.0,
            "adx": 18.5,
            "rsi": 25.0,
        },
    ]
    display_historical_signals(signals, "ZECUSDT")
    captured = capsys.readouterr()
    assert "ZECUSDT" in captured.out
    assert "LONG" in captured.out
    assert "RANGING" in captured.out


def test_display_historical_signals_empty(capsys):
    display_historical_signals([], "ZECUSDT")
    captured = capsys.readouterr()
    assert "No historical" in captured.out


def test_display_backtest_results(capsys):
    result = {
        "start_date": "2026-01-01",
        "end_date": "2026-02-07",
        "stats": {
            "initial_capital": 10000,
            "final_capital": 11500,
            "total_pnl": 1500,
            "total_return_pct": 15.0,
            "total_trades": 20,
            "win_rate": 60.0,
            "avg_win": 150.0,
            "avg_loss": -75.0,
            "max_drawdown_pct": 5.2,
            "profit_factor": 2.0,
            "sharpe_ratio": 1.5,
            "regime_breakdown": {
                "TRENDING": {"trades": 12, "wins": 8, "win_rate": 66.7},
                "RANGING": {"trades": 8, "wins": 4, "win_rate": 50.0},
            },
        },
        "trades": [
            {
                "entry_time": pd.Timestamp("2026-01-15 10:00"),
                "direction": "LONG",
                "regime": "TRENDING",
                "entry_price": 230.0,
                "exit_price": 240.0,
                "pnl": 95.0,
                "exit_reason": "SIGNAL_REVERSE",
            },
        ],
        "equity_curve": [],
    }
    display_backtest_results(result, "ZECUSDT", "1h")
    captured = capsys.readouterr()
    assert "ZECUSDT" in captured.out
    assert "10,000" in captured.out
    assert "Win Rate" in captured.out
    assert "TRENDING" in captured.out
