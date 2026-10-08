"""Tests for bot.py — CLI parsing, coin validation, scan cycle, dashboard."""

import os
import sys
import pytest
from unittest.mock import patch, MagicMock
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bot import (
    parse_args,
    validate_coin,
    scan_and_trade,
    log_trade,
    _pnl_str,
)


# --- CLI arg parsing ---

class TestParseArgs:
    def test_single_coin(self):
        args = parse_args(["BTC"])
        assert args.coin == "BTC"
        assert args.interval == 5
        assert args.capital == 10000

    def test_custom_interval(self):
        args = parse_args(["BTC", "--interval", "10"])
        assert args.interval == 10

    def test_custom_capital(self):
        args = parse_args(["ETH", "--capital", "5000"])
        assert args.capital == 5000

    def test_custom_log_dir(self):
        args = parse_args(["BTC", "--log-dir", "/tmp/bot_logs"])
        assert args.log_dir == "/tmp/bot_logs"

    def test_reset_flag(self):
        args = parse_args(["BTC", "--reset"])
        assert args.reset is True

    def test_state_file(self):
        args = parse_args(["BTC", "--state-file", "custom.json"])
        assert args.state_file == "custom.json"

    def test_no_coin_exits(self):
        with pytest.raises(SystemExit):
            parse_args([])


# --- Coin validation ---

class TestValidateCoin:
    def test_valid_coin(self):
        assert validate_coin("BTC") == "BTC"

    def test_lowercase_uppercased(self):
        assert validate_coin("eth") == "ETH"

    def test_rejects_numbers(self):
        with pytest.raises(SystemExit):
            validate_coin("123")

    def test_rejects_flag_like(self):
        with pytest.raises(SystemExit):
            validate_coin("--interval")

    def test_rejects_path(self):
        with pytest.raises(SystemExit):
            validate_coin("/usr/bin/foo")

    def test_rejects_single_char(self):
        with pytest.raises(SystemExit):
            validate_coin("B")

    def test_rejects_empty_string(self):
        with pytest.raises(SystemExit):
            validate_coin("")


# --- PnL formatting ---

class TestPnlStr:
    def test_positive_pnl(self):
        s = _pnl_str(5.25)
        assert "+5.25" in s

    def test_negative_pnl(self):
        s = _pnl_str(-3.10)
        assert "-3.10" in s

    def test_zero_pnl(self):
        s = _pnl_str(0.0)
        assert "+0.00" in s


# --- Trade log ---

class TestLogTrade:
    def test_log_creates_csv(self, tmp_path):
        trade = {
            "coin": "BTC", "direction": "LONG", "regime": "TRENDING",
            "entry_time": "2026-02-08T12:00:00Z", "entry_price": 100.0,
            "exit_time": "2026-02-08T14:00:00Z", "exit_price": 110.0,
            "size": 0.5, "pnl": 4.89, "exit_reason": "SIGNAL_REVERSE",
        }
        log_trade(trade, str(tmp_path))
        csv_path = tmp_path / "paper_trades.csv"
        assert csv_path.exists()
        lines = csv_path.read_text().strip().split("\n")
        assert len(lines) == 2  # header + 1 row
        assert "BTC" in lines[1]

    def test_log_appends(self, tmp_path):
        trade1 = {
            "coin": "BTC", "direction": "LONG", "regime": "TRENDING",
            "entry_time": "t1", "entry_price": 100.0,
            "exit_time": "t2", "exit_price": 110.0,
            "size": 0.5, "pnl": 5.0, "exit_reason": "STOP_LOSS",
        }
        trade2 = {
            "coin": "ETH", "direction": "SHORT", "regime": "RANGING",
            "entry_time": "t3", "entry_price": 2000.0,
            "exit_time": "t4", "exit_price": 1950.0,
            "size": 0.1, "pnl": 4.9, "exit_reason": "REGIME_CHANGE",
        }
        log_trade(trade1, str(tmp_path))
        log_trade(trade2, str(tmp_path))
        csv_path = tmp_path / "paper_trades.csv"
        lines = csv_path.read_text().strip().split("\n")
        assert len(lines) == 3  # header + 2 rows


# --- Scan cycle (mocked fetch) ---

def _make_mock_df(n=200):
    """Build a minimal DataFrame that add_all_indicators can process."""
    np.random.seed(42)
    close = 100.0 + np.cumsum(np.random.randn(n) * 0.5)
    high = close + np.abs(np.random.randn(n) * 0.3)
    low = close - np.abs(np.random.randn(n) * 0.3)
    return pd.DataFrame({
        "open_time": pd.date_range("2025-01-01", periods=n, freq="h"),
        "open": close + np.random.randn(n) * 0.1,
        "high": high,
        "low": low,
        "close": close,
        "volume": np.random.rand(n) * 1000 + 100,
        "close_time": pd.date_range("2025-01-01", periods=n, freq="h"),
    })


class TestScanAndTrade:
    @patch("bot.notify_signal_change")
    @patch("bot.notify_trade_open")
    @patch("bot.notify_trade_close")
    @patch("bot.insert_signal")
    @patch("bot.close_signal_by_coin_tf")
    @patch("bot.fetch_klines")
    def test_scan_returns_price_info(self, mock_fetch, mock_close_sig,
                                     mock_insert, mock_notify_close,
                                     mock_notify_open, mock_notify_signal):
        """scan_and_trade should return dict with price and regime info."""
        mock_fetch.return_value = _make_mock_df()
        from paper_trading.engine import PaperEngine
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
            engine = PaperEngine(state_file=f.name)
        prev_regime = {}

        result = scan_and_trade(engine, "BTC", prev_regime)
        assert result is not None
        assert "price" in result
        assert "regime" in result
        assert result["regime"] in ("TRENDING", "RANGING")
        os.unlink(f.name)

    @patch("bot.fetch_klines")
    def test_scan_api_error_returns_none(self, mock_fetch):
        """API failure should return None, not crash."""
        mock_fetch.side_effect = ConnectionError("API timeout")
        from paper_trading.engine import PaperEngine
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
            engine = PaperEngine(state_file=f.name)
        prev_regime = {}

        result = scan_and_trade(engine, "BTC", prev_regime)
        assert result is None
        os.unlink(f.name)
