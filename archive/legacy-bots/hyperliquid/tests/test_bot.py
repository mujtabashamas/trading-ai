"""Tests for bot.py — signal tracker, CLI parsing, formatting, scan cycle."""

import os
import sys
import pytest
from unittest.mock import patch, MagicMock
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bot import (
    SignalTracker,
    parse_args,
    format_console_line,
    format_log_entry,
    scan_coin,
    validate_coins,
)


# --- SignalTracker ---

class TestSignalTracker:
    def test_first_signal_always_changed(self):
        tracker = SignalTracker()
        assert tracker.has_changed("BTC", "1h", "LONG", 50) is True

    def test_same_signal_not_changed(self):
        tracker = SignalTracker()
        tracker.update("BTC", "1h", "LONG", 50)
        assert tracker.has_changed("BTC", "1h", "LONG", 50) is False

    def test_direction_change_detected(self):
        tracker = SignalTracker()
        tracker.update("BTC", "1h", "LONG", 50)
        assert tracker.has_changed("BTC", "1h", "SHORT", 50) is True

    def test_neutral_to_long_detected(self):
        tracker = SignalTracker()
        tracker.update("BTC", "1h", "NEUTRAL", 0)
        assert tracker.has_changed("BTC", "1h", "LONG", 30) is True

    def test_strength_change_above_threshold(self):
        tracker = SignalTracker()
        tracker.update("BTC", "1h", "LONG", 50)
        assert tracker.has_changed("BTC", "1h", "LONG", 61) is True

    def test_strength_change_below_threshold(self):
        tracker = SignalTracker()
        tracker.update("BTC", "1h", "LONG", 50)
        assert tracker.has_changed("BTC", "1h", "LONG", 55) is False

    def test_strength_change_exact_threshold(self):
        tracker = SignalTracker()
        tracker.update("BTC", "1h", "LONG", 50)
        # Exactly 10 difference — should trigger
        assert tracker.has_changed("BTC", "1h", "LONG", 60) is True

    def test_different_coins_independent(self):
        tracker = SignalTracker()
        tracker.update("BTC", "1h", "LONG", 50)
        # ETH never seen — should be changed
        assert tracker.has_changed("ETH", "1h", "LONG", 50) is True
        # BTC same — not changed
        assert tracker.has_changed("BTC", "1h", "LONG", 50) is False

    def test_different_timeframes_independent(self):
        tracker = SignalTracker()
        tracker.update("BTC", "1h", "LONG", 50)
        tracker.update("BTC", "4h", "SHORT", 40)
        assert tracker.has_changed("BTC", "1h", "LONG", 50) is False
        assert tracker.has_changed("BTC", "4h", "SHORT", 40) is False
        assert tracker.has_changed("BTC", "1h", "SHORT", 50) is True

    def test_update_then_get_last(self):
        tracker = SignalTracker()
        tracker.update("BTC", "1h", "LONG", 50)
        last = tracker.get_last("BTC", "1h")
        assert last == {"signal": "LONG", "strength": 50}

    def test_get_last_unknown_returns_none(self):
        tracker = SignalTracker()
        assert tracker.get_last("BTC", "1h") is None

    def test_custom_strength_threshold(self):
        tracker = SignalTracker(strength_threshold=20)
        tracker.update("BTC", "1h", "LONG", 50)
        # 15 diff < 20 threshold
        assert tracker.has_changed("BTC", "1h", "LONG", 65) is False
        # 20 diff >= 20 threshold
        assert tracker.has_changed("BTC", "1h", "LONG", 70) is True


# --- CLI arg parsing ---

class TestParseArgs:
    def test_single_coin(self):
        args = parse_args(["BTC"])
        assert args.coins == ["BTC"]
        assert args.interval == 1
        assert len(args.timeframes) == 7

    def test_multiple_coins(self):
        args = parse_args(["BTC", "ETH", "SOL"])
        assert args.coins == ["BTC", "ETH", "SOL"]

    def test_custom_interval(self):
        args = parse_args(["BTC", "--interval", "5"])
        assert args.interval == 5

    def test_custom_timeframes(self):
        args = parse_args(["BTC", "--timeframes", "1h", "4h"])
        assert args.timeframes == ["1h", "4h"]

    def test_custom_log_dir(self):
        args = parse_args(["BTC", "--log-dir", "/tmp/bot_logs"])
        assert args.log_dir == "/tmp/bot_logs"

    def test_all_options(self):
        args = parse_args([
            "BTC", "ETH",
            "--interval", "15",
            "--timeframes", "1h", "4h", "1d",
            "--log-dir", "my_logs",
        ])
        assert args.coins == ["BTC", "ETH"]
        assert args.interval == 15
        assert args.timeframes == ["1h", "4h", "1d"]
        assert args.log_dir == "my_logs"

    def test_no_coins_exits(self):
        with pytest.raises(SystemExit):
            parse_args([])


# --- Formatting ---

class TestFormatting:
    def _make_result(self, signal="LONG", strength=50, regime="TRENDING",
                     reason="EMA cross"):
        return {
            "signal": signal,
            "strength": strength,
            "regime": regime,
            "adx": 30.5,
            "close": 100.0,
            "stop_loss": 95.0,
            "take_profit": 110.0,
            "reason": reason,
            "indicators": {
                "rsi": 45.0,
                "ema_8": 101.0,
                "ema_21": 99.0,
                "bb_upper": 105.0,
                "bb_lower": 95.0,
            },
        }

    def test_console_line_contains_key_info(self):
        result = self._make_result()
        line = format_console_line("BTC", "1h", result)
        assert "LONG" in line
        assert "BTC" in line
        assert "1h" in line
        assert "50" in line
        assert "TRENDING" in line

    def test_console_line_short_signal(self):
        result = self._make_result(signal="SHORT", regime="RANGING")
        line = format_console_line("ETH", "4h", result)
        assert "SHORT" in line
        assert "RANGING" in line

    def test_log_entry_structured(self):
        result = self._make_result()
        entry = format_log_entry("BTC", "1h", result)
        assert "coin=BTC" in entry
        assert "tf=1h" in entry
        assert "signal=LONG" in entry
        assert "strength=50" in entry
        assert "regime=TRENDING" in entry
        assert "reason=EMA cross" in entry
        assert "rsi=45.0" in entry

    def test_log_entry_none_indicators_omitted(self):
        result = self._make_result()
        result["indicators"]["ema_55"] = None
        entry = format_log_entry("BTC", "1h", result)
        assert "ema_55" not in entry


# --- Scan cycle (mocked fetch) ---

def _make_mock_df(n=200):
    """Build a minimal DataFrame that add_all_indicators can process."""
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


class TestScanCoin:
    @patch("bot.fetch_klines")
    def test_scan_logs_first_signal(self, mock_fetch):
        """First scan should always log since tracker is empty."""
        mock_fetch.return_value = _make_mock_df()
        tracker = SignalTracker()
        file_loggers = {}

        logged = scan_coin("BTC", ["1h"], tracker, file_loggers, "/tmp/test_bot_logs")

        assert len(logged) == 1
        coin, tf, result = logged[0]
        assert coin == "BTC"
        assert tf == "1h"
        assert result["signal"] in ("LONG", "SHORT", "NEUTRAL")

    @patch("bot.fetch_klines")
    def test_scan_dedup_same_signal(self, mock_fetch):
        """Second scan with same result should not log."""
        mock_fetch.return_value = _make_mock_df()
        tracker = SignalTracker()
        file_loggers = {}

        # First scan — logs
        logged1 = scan_coin("BTC", ["1h"], tracker, file_loggers, "/tmp/test_bot_logs")
        assert len(logged1) == 1

        # Second scan with same data — should not log
        logged2 = scan_coin("BTC", ["1h"], tracker, file_loggers, "/tmp/test_bot_logs")
        assert len(logged2) == 0

    @patch("bot.fetch_klines")
    def test_scan_multiple_timeframes(self, mock_fetch):
        """Scan across multiple timeframes logs each independently."""
        mock_fetch.return_value = _make_mock_df()
        tracker = SignalTracker()
        file_loggers = {}

        logged = scan_coin("BTC", ["1h", "4h"], tracker, file_loggers, "/tmp/test_bot_logs")

        assert len(logged) == 2
        tfs = {l[1] for l in logged}
        assert tfs == {"1h", "4h"}

    @patch("bot.fetch_klines")
    def test_scan_api_error_continues(self, mock_fetch):
        """API failure on one tf should not crash — other tfs still process."""
        call_count = 0

        def side_effect(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise ConnectionError("API timeout")
            return _make_mock_df()

        mock_fetch.side_effect = side_effect
        tracker = SignalTracker()
        file_loggers = {}

        # First tf fails, second succeeds
        logged = scan_coin("BTC", ["1h", "4h"], tracker, file_loggers, "/tmp/test_bot_logs")
        assert len(logged) == 1
        assert logged[0][1] == "4h"

    @patch("bot.fetch_klines")
    def test_scan_creates_log_file(self, mock_fetch, tmp_path):
        """Scan should create a log file in the specified directory."""
        mock_fetch.return_value = _make_mock_df()
        tracker = SignalTracker()
        file_loggers = {}

        log_dir = str(tmp_path / "logs")
        scan_coin("BTC", ["1h"], tracker, file_loggers, log_dir)

        assert os.path.isdir(log_dir)
        log_files = os.listdir(log_dir)
        assert len(log_files) == 1
        assert log_files[0].startswith("BTC_")
        assert log_files[0].endswith(".log")


# --- Coin validation ---

class TestValidateCoins:
    def test_valid_coins(self):
        assert validate_coins(["BTC", "ETH", "SOL"]) == ["BTC", "ETH", "SOL"]

    def test_lowercase_uppercased(self):
        assert validate_coins(["btc", "eth"]) == ["BTC", "ETH"]

    def test_rejects_numbers(self):
        with pytest.raises(SystemExit):
            validate_coins(["123"])

    def test_rejects_flag_like(self):
        with pytest.raises(SystemExit):
            validate_coins(["--interval"])

    def test_rejects_path(self):
        with pytest.raises(SystemExit):
            validate_coins(["/usr/bin/foo"])

    def test_rejects_mixed_alphanumeric(self):
        with pytest.raises(SystemExit):
            validate_coins(["BTC123"])

    def test_rejects_single_char(self):
        with pytest.raises(SystemExit):
            validate_coins(["B"])

    def test_rejects_empty_string(self):
        with pytest.raises(SystemExit):
            validate_coins([""])
