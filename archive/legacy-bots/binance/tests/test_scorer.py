"""Tests for scorer.py — log parsing, signal scoring, report generation."""

import os
import sys
import pytest
from datetime import datetime, timezone
from unittest.mock import patch

import pandas as pd
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from scorer import (
    parse_log_entry,
    parse_log_file,
    score_signal,
    generate_report,
    generate_detail_lines,
    parse_args,
    _strength_bucket,
)


# ---- parse_log_entry ----

class TestParseLogEntry:
    def test_valid_long_entry(self):
        line = (
            "2026-02-08 14:00:00 coin=BTC | tf=1h | signal=LONG | "
            "strength=65 | regime=TRENDING | adx=28.5 | close=42150.0 | "
            "stop_loss=41500.0 | reason=EMA cross"
        )
        entry = parse_log_entry(line)
        assert entry is not None
        assert entry["coin"] == "BTC"
        assert entry["tf"] == "1h"
        assert entry["signal"] == "LONG"
        assert entry["strength"] == 65
        assert entry["regime"] == "TRENDING"
        assert entry["adx"] == 28.5
        assert entry["close"] == 42150.0
        assert entry["reason"] == "EMA cross"
        assert entry["timestamp"] == datetime(2026, 2, 8, 14, 0, 0, tzinfo=timezone.utc)

    def test_valid_short_entry(self):
        line = (
            "2026-02-08 10:30:00 coin=ETH | tf=4h | signal=SHORT | "
            "strength=40 | regime=RANGING | adx=18.0 | close=3200.5 | "
            "stop_loss=3300.0 | reason=BB upper touch"
        )
        entry = parse_log_entry(line)
        assert entry is not None
        assert entry["signal"] == "SHORT"
        assert entry["strength"] == 40
        assert entry["regime"] == "RANGING"

    def test_neutral_entry_parsed(self):
        line = (
            "2026-02-08 12:00:00 coin=SOL | tf=15m | signal=NEUTRAL | "
            "strength=0 | regime=RANGING | adx=15.0 | close=120.0 | "
            "stop_loss=N/A | reason=No signal"
        )
        entry = parse_log_entry(line)
        assert entry is not None
        assert entry["signal"] == "NEUTRAL"

    def test_entry_with_indicator_fields(self):
        line = (
            "2026-02-08 14:00:00 coin=BTC | tf=1h | signal=LONG | "
            "strength=50 | regime=TRENDING | adx=30.0 | close=42000.0 | "
            "stop_loss=41000.0 | reason=EMA cross | rsi=45.0 | ema_8=421.0"
        )
        entry = parse_log_entry(line)
        assert entry is not None
        assert entry["close"] == 42000.0

    def test_empty_line_returns_none(self):
        assert parse_log_entry("") is None
        assert parse_log_entry("   ") is None

    def test_no_timestamp_returns_none(self):
        line = "coin=BTC | tf=1h | signal=LONG | strength=50 | close=42000.0"
        assert parse_log_entry(line) is None

    def test_missing_required_field_returns_none(self):
        # Missing close
        line = (
            "2026-02-08 14:00:00 coin=BTC | tf=1h | signal=LONG | strength=50"
        )
        assert parse_log_entry(line) is None

    def test_invalid_signal_returns_none(self):
        line = (
            "2026-02-08 14:00:00 coin=BTC | tf=1h | signal=INVALID | "
            "strength=50 | close=42000.0"
        )
        assert parse_log_entry(line) is None

    def test_invalid_strength_returns_none(self):
        line = (
            "2026-02-08 14:00:00 coin=BTC | tf=1h | signal=LONG | "
            "strength=abc | close=42000.0"
        )
        assert parse_log_entry(line) is None

    def test_adx_na_becomes_none(self):
        line = (
            "2026-02-08 14:00:00 coin=BTC | tf=1h | signal=LONG | "
            "strength=50 | regime=TRENDING | adx=N/A | close=42000.0 | "
            "stop_loss=N/A | reason=test"
        )
        entry = parse_log_entry(line)
        assert entry is not None
        assert entry["adx"] is None


# ---- parse_log_file ----

class TestParseLogFile:
    def test_parse_file_skips_neutral(self, tmp_path):
        log_content = (
            "2026-02-08 14:00:00 coin=BTC | tf=1h | signal=LONG | "
            "strength=50 | regime=TRENDING | adx=28.0 | close=42000.0 | "
            "stop_loss=41000.0 | reason=EMA cross\n"
            "2026-02-08 14:05:00 coin=BTC | tf=1h | signal=NEUTRAL | "
            "strength=0 | regime=RANGING | adx=15.0 | close=42050.0 | "
            "stop_loss=N/A | reason=No signal\n"
            "2026-02-08 14:10:00 coin=BTC | tf=1h | signal=SHORT | "
            "strength=45 | regime=RANGING | adx=18.0 | close=42100.0 | "
            "stop_loss=42600.0 | reason=BB upper\n"
        )
        log_file = tmp_path / "BTC_2026-02-08.log"
        log_file.write_text(log_content)

        entries = parse_log_file(str(log_file))
        assert len(entries) == 2
        assert entries[0]["signal"] == "LONG"
        assert entries[1]["signal"] == "SHORT"

    def test_parse_file_empty(self, tmp_path):
        log_file = tmp_path / "empty.log"
        log_file.write_text("")
        entries = parse_log_file(str(log_file))
        assert entries == []

    def test_parse_file_all_invalid(self, tmp_path):
        log_file = tmp_path / "bad.log"
        log_file.write_text("not a valid line\nanother bad line\n")
        entries = parse_log_file(str(log_file))
        assert entries == []


# ---- score_signal ----

def _make_price_df(base_price, n, direction="up", tf_minutes=60):
    """Build a price DataFrame with controlled direction for testing.

    Args:
        base_price: Starting close price.
        n: Number of candles.
        direction: "up" for rising prices, "down" for falling.
        tf_minutes: Candle interval in minutes.
    """
    if direction == "up":
        closes = [base_price + i * 10.0 for i in range(n)]
    elif direction == "down":
        closes = [base_price - i * 10.0 for i in range(n)]
    else:  # flat
        closes = [base_price] * n

    highs = [c + 5.0 for c in closes]
    lows = [c - 5.0 for c in closes]
    start = datetime(2026, 2, 8, 10, 0, 0, tzinfo=timezone.utc)

    return pd.DataFrame({
        "open_time": pd.date_range(start, periods=n, freq=f"{tf_minutes}min"),
        "open": closes,
        "high": highs,
        "low": lows,
        "close": closes,
        "volume": [1000.0] * n,
        "close_time": pd.date_range(start, periods=n, freq=f"{tf_minutes}min"),
    })


class TestScoreSignal:
    def test_long_correct_price_up(self):
        """LONG signal followed by rising prices → hit=True."""
        df = _make_price_df(base_price=100.0, n=50, direction="up")
        mock_fetch = lambda *a, **kw: df

        signal_time = datetime(2026, 2, 8, 10, 0, 0, tzinfo=timezone.utc)
        result = score_signal(
            "BTC", "1h", signal_time, 100.0, "LONG", lookahead=10,
            fetch_fn=mock_fetch,
        )
        assert result is not None
        assert result["hit"] is True
        assert result["change_pct"] > 0
        assert result["mfe_pct"] > 0

    def test_long_incorrect_price_down(self):
        """LONG signal followed by falling prices → hit=False."""
        df = _make_price_df(base_price=100.0, n=50, direction="down")
        mock_fetch = lambda *a, **kw: df

        signal_time = datetime(2026, 2, 8, 10, 0, 0, tzinfo=timezone.utc)
        result = score_signal(
            "BTC", "1h", signal_time, 100.0, "LONG", lookahead=10,
            fetch_fn=mock_fetch,
        )
        assert result is not None
        assert result["hit"] is False
        assert result["change_pct"] < 0

    def test_short_correct_price_down(self):
        """SHORT signal followed by falling prices → hit=True."""
        df = _make_price_df(base_price=100.0, n=50, direction="down")
        mock_fetch = lambda *a, **kw: df

        signal_time = datetime(2026, 2, 8, 10, 0, 0, tzinfo=timezone.utc)
        result = score_signal(
            "ETH", "4h", signal_time, 100.0, "SHORT", lookahead=10,
            fetch_fn=mock_fetch,
        )
        assert result is not None
        assert result["hit"] is True
        assert result["mfe_pct"] > 0  # MFE for SHORT is positive when price drops

    def test_short_incorrect_price_up(self):
        """SHORT signal followed by rising prices → hit=False."""
        df = _make_price_df(base_price=100.0, n=50, direction="up")
        mock_fetch = lambda *a, **kw: df

        signal_time = datetime(2026, 2, 8, 10, 0, 0, tzinfo=timezone.utc)
        result = score_signal(
            "ETH", "4h", signal_time, 100.0, "SHORT", lookahead=10,
            fetch_fn=mock_fetch,
        )
        assert result is not None
        assert result["hit"] is False
        assert result["mae_pct"] < 0  # MAE for SHORT is negative when price rises

    def test_empty_df_returns_none(self):
        """Empty fetch → None."""
        mock_fetch = lambda *a, **kw: pd.DataFrame(
            columns=["open_time", "open", "high", "low", "close", "volume", "close_time"])

        signal_time = datetime(2026, 2, 8, 10, 0, 0, tzinfo=timezone.utc)
        result = score_signal(
            "BTC", "1h", signal_time, 100.0, "LONG", lookahead=10,
            fetch_fn=mock_fetch,
        )
        assert result is None

    def test_insufficient_lookahead_returns_none(self):
        """Not enough candles after signal → None."""
        df = _make_price_df(base_price=100.0, n=5, direction="up")
        mock_fetch = lambda *a, **kw: df

        signal_time = datetime(2026, 2, 8, 10, 0, 0, tzinfo=timezone.utc)
        result = score_signal(
            "BTC", "1h", signal_time, 100.0, "LONG", lookahead=10,
            fetch_fn=mock_fetch,
        )
        assert result is None

    def test_signal_time_not_in_data_returns_none(self):
        """Signal time is after all candles → None."""
        df = _make_price_df(base_price=100.0, n=20, direction="up")
        mock_fetch = lambda *a, **kw: df

        # Signal time way in the future
        signal_time = datetime(2026, 3, 1, 0, 0, 0, tzinfo=timezone.utc)
        result = score_signal(
            "BTC", "1h", signal_time, 100.0, "LONG", lookahead=5,
            fetch_fn=mock_fetch,
        )
        assert result is None


# ---- MFE / MAE calculation ----

class TestMfeMae:
    def test_mfe_mae_long(self):
        """Verify MFE/MAE for LONG with known price series."""
        # Build a specific price pattern: up to 120, dip to 90, end at 110
        closes = [100, 110, 120, 115, 105, 95, 90, 95, 100, 110, 110,
                  110, 110, 110, 110, 110, 110, 110, 110, 110]
        highs = [c + 2 for c in closes]
        lows = [c - 2 for c in closes]
        start = datetime(2026, 2, 8, 10, 0, 0, tzinfo=timezone.utc)
        df = pd.DataFrame({
            "open_time": pd.date_range(start, periods=len(closes), freq="60min"),
            "open": closes,
            "high": highs,
            "low": lows,
            "close": closes,
            "volume": [1000] * len(closes),
            "close_time": pd.date_range(start, periods=len(closes), freq="60min"),
        })
        mock_fetch = lambda *a, **kw: df

        signal_time = start
        result = score_signal(
            "BTC", "1h", signal_time, 100.0, "LONG", lookahead=10,
            fetch_fn=mock_fetch,
        )
        assert result is not None
        # MFE: highest high in window (candles 1-10) = 122 (close=120+2)
        assert result["mfe_pct"] > 0
        # MAE: lowest low in window = 88 (close=90-2)
        assert result["mae_pct"] < 0

    def test_mfe_mae_short(self):
        """Verify MFE/MAE for SHORT with known price series."""
        # Price drops from 100: SHORT is profitable
        closes = [100, 95, 90, 85, 80, 82, 84, 80, 78, 80, 82,
                  82, 82, 82, 82, 82, 82, 82, 82, 82]
        highs = [c + 3 for c in closes]
        lows = [c - 3 for c in closes]
        start = datetime(2026, 2, 8, 10, 0, 0, tzinfo=timezone.utc)
        df = pd.DataFrame({
            "open_time": pd.date_range(start, periods=len(closes), freq="60min"),
            "open": closes,
            "high": highs,
            "low": lows,
            "close": closes,
            "volume": [1000] * len(closes),
            "close_time": pd.date_range(start, periods=len(closes), freq="60min"),
        })
        mock_fetch = lambda *a, **kw: df

        signal_time = start
        result = score_signal(
            "BTC", "1h", signal_time, 100.0, "SHORT", lookahead=10,
            fetch_fn=mock_fetch,
        )
        assert result is not None
        assert result["hit"] is True
        # MFE for SHORT: price went down, so favorable = (100 - lowest_low)/100
        # Lowest low = 78 - 3 = 75, MFE = (100 - 75) / 100 * 100 = 25%
        assert result["mfe_pct"] > 0
        # MAE for SHORT: unfavorable = (100 - highest_high) / 100
        # Highest high = 95 + 3 = 98, MAE = (100 - 98) / 100 * 100 = 2%
        assert result["mae_pct"] > 0  # Small positive since price mostly dropped


# ---- generate_report ----

class TestGenerateReport:
    def _make_scored_signals(self):
        """Build a set of scored signals for report testing."""
        return [
            {"coin": "BTC", "tf": "1h", "signal": "LONG", "strength": 65,
             "regime": "TRENDING", "hit": True, "change_pct": 1.5,
             "mfe_pct": 2.0, "mae_pct": -0.3, "close": 42000, "close_after": 42630,
             "timestamp": datetime(2026, 2, 8, 14, 0, tzinfo=timezone.utc),
             "adx": 28.0, "stop_loss": None, "reason": "EMA cross"},
            {"coin": "BTC", "tf": "4h", "signal": "LONG", "strength": 40,
             "regime": "TRENDING", "hit": False, "change_pct": -0.8,
             "mfe_pct": 0.2, "mae_pct": -1.0, "close": 42000, "close_after": 41664,
             "timestamp": datetime(2026, 2, 8, 10, 0, tzinfo=timezone.utc),
             "adx": 30.0, "stop_loss": None, "reason": "EMA cross"},
            {"coin": "ETH", "tf": "1h", "signal": "SHORT", "strength": 55,
             "regime": "RANGING", "hit": True, "change_pct": -1.2,
             "mfe_pct": 1.5, "mae_pct": -0.2, "close": 3200, "close_after": 3161.6,
             "timestamp": datetime(2026, 2, 8, 12, 0, tzinfo=timezone.utc),
             "adx": 18.0, "stop_loss": None, "reason": "BB upper"},
            {"coin": "ETH", "tf": "1h", "signal": "SHORT", "strength": 20,
             "regime": "RANGING", "hit": False, "change_pct": 0.5,
             "mfe_pct": 0.1, "mae_pct": -0.7, "close": 3200, "close_after": 3216,
             "timestamp": datetime(2026, 2, 8, 13, 0, tzinfo=timezone.utc),
             "adx": 15.0, "stop_loss": None, "reason": "BB upper"},
        ]

    def test_report_contains_header(self):
        signals = self._make_scored_signals()
        report = generate_report(signals)
        assert "Signal Accuracy Report" in report

    def test_report_total_count(self):
        signals = self._make_scored_signals()
        report = generate_report(signals)
        assert "Total signals scored: 4" in report

    def test_report_overall_accuracy(self):
        signals = self._make_scored_signals()
        report = generate_report(signals)
        # 2 hits / 4 total = 50%
        assert "50.0%" in report

    def test_report_direction_breakdown(self):
        signals = self._make_scored_signals()
        report = generate_report(signals)
        assert "By direction:" in report
        assert "LONG:" in report
        assert "SHORT:" in report

    def test_report_regime_breakdown(self):
        signals = self._make_scored_signals()
        report = generate_report(signals)
        assert "By regime:" in report
        assert "TRENDING:" in report
        assert "RANGING:" in report

    def test_report_timeframe_breakdown(self):
        signals = self._make_scored_signals()
        report = generate_report(signals)
        assert "By timeframe:" in report
        assert "1h:" in report
        assert "4h:" in report

    def test_report_strength_buckets(self):
        signals = self._make_scored_signals()
        report = generate_report(signals)
        assert "By strength bucket:" in report

    def test_report_top_performers(self):
        signals = self._make_scored_signals()
        report = generate_report(signals)
        assert "Top performers:" in report

    def test_report_worst(self):
        signals = self._make_scored_signals()
        report = generate_report(signals)
        assert "Worst:" in report

    def test_report_empty_returns_message(self):
        report = generate_report([])
        assert "No signals to report" in report


# ---- generate_detail_lines ----

class TestGenerateDetailLines:
    def test_detail_has_header_and_rows(self):
        signals = [
            {"coin": "BTC", "tf": "1h", "signal": "LONG", "strength": 65,
             "regime": "TRENDING", "hit": True, "change_pct": 1.5,
             "mfe_pct": 2.0, "mae_pct": -0.3, "close": 42000, "close_after": 42630,
             "timestamp": datetime(2026, 2, 8, 14, 0, tzinfo=timezone.utc)},
        ]
        lines = generate_detail_lines(signals)
        assert len(lines) == 3  # header + separator + 1 row
        assert "time" in lines[0]
        assert "YES" in lines[2]

    def test_detail_no_signal(self):
        lines = generate_detail_lines([])
        assert len(lines) == 2  # header + separator only


# ---- strength bucket ----

class TestStrengthBucket:
    def test_weak(self):
        assert _strength_bucket(10) == "1-30 (weak)"
        assert _strength_bucket(30) == "1-30 (weak)"

    def test_moderate(self):
        assert _strength_bucket(31) == "31-60 (moderate)"
        assert _strength_bucket(60) == "31-60 (moderate)"

    def test_strong(self):
        assert _strength_bucket(61) == "61-100 (strong)"
        assert _strength_bucket(100) == "61-100 (strong)"


# ---- CLI arg parsing ----

class TestScorerArgs:
    def test_defaults(self):
        args = parse_args([])
        assert args.log_dir == "logs"
        assert args.output == "results"
        assert args.lookahead == 10
        assert args.coins is None

    def test_custom_args(self):
        args = parse_args([
            "--log-dir", "my_logs",
            "--output", "my_results",
            "--lookahead", "5",
            "--coins", "BTC", "ETH",
        ])
        assert args.log_dir == "my_logs"
        assert args.output == "my_results"
        assert args.lookahead == 5
        assert args.coins == ["BTC", "ETH"]
