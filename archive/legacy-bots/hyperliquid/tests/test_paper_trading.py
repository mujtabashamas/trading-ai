"""Tests for paper trading engine and CLI.

Tests cover: position management, PnL, stop loss, exits, process scan,
state persistence, stats, take profit, trailing stop, soft regime change,
strength gate, cooldown, and state v2 backward compat.
"""

import json
import os
import tempfile
from datetime import datetime, timezone
from unittest.mock import patch, MagicMock

import pytest

from paper_trading.engine import PaperEngine


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _now_str():
    return datetime.now(timezone.utc).isoformat()


def _make_signal(signal="LONG", strength=50, regime="TRENDING", close=100.0, atr=4.0):
    """Build a signal_result dict like evaluate_signals() returns."""
    return {
        "signal": signal,
        "strength": strength,
        "regime": regime,
        "close": close,
        "indicators": {"atr": atr},
        "reason": "test",
    }


def _make_row(high=105.0, low=95.0, close=100.0):
    """Build a minimal df_row dict for process_scan."""
    return {"high": high, "low": low, "close": close}


# ===========================================================================
# Position open/close (5 tests)
# ===========================================================================

class TestPositionOpenClose:
    def test_open_long(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        pos = engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        assert pos is not None
        assert pos["direction"] == "LONG"
        assert pos["entry_price"] == 100.0
        assert pos["stop_loss"] == 90.0  # 100 - 4*2.5
        assert pos["size"] > 0
        assert "BTC" in engine.positions

    def test_open_short(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        pos = engine.open_position("ETH", "SHORT", 2000.0, 80.0, "RANGING", _now_str())
        assert pos is not None
        assert pos["direction"] == "SHORT"
        assert pos["stop_loss"] == 2200.0  # 2000 + 80*2.5

    def test_reject_duplicate_position(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        pos2 = engine.open_position("BTC", "SHORT", 105.0, 4.0, "TRENDING", _now_str())
        assert pos2 is None

    def test_reject_invalid_atr(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        assert engine.open_position("BTC", "LONG", 100.0, 0, "TRENDING", _now_str()) is None
        assert engine.open_position("BTC", "LONG", 100.0, -1, "TRENDING", _now_str()) is None
        assert engine.open_position("BTC", "LONG", 100.0, None, "TRENDING", _now_str()) is None

    def test_commission_deducted_on_open(self, tmp_path):
        engine = PaperEngine(initial_capital=10000, state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        assert engine.capital < 10000


# ===========================================================================
# PnL calculation (4 tests)
# ===========================================================================

class TestPnLCalculation:
    def test_long_profit(self, tmp_path):
        engine = PaperEngine(initial_capital=10000, state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        trade = engine.close_position("BTC", 110.0, _now_str(), "SIGNAL_REVERSE")
        assert trade is not None
        assert trade["pnl"] > 0  # price went up for LONG

    def test_long_loss(self, tmp_path):
        engine = PaperEngine(initial_capital=10000, state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        trade = engine.close_position("BTC", 90.0, _now_str(), "STOP_LOSS")
        assert trade is not None
        assert trade["pnl"] < 0

    def test_short_profit(self, tmp_path):
        engine = PaperEngine(initial_capital=10000, state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "SHORT", 100.0, 4.0, "TRENDING", _now_str())
        trade = engine.close_position("BTC", 90.0, _now_str(), "SIGNAL_REVERSE")
        assert trade is not None
        assert trade["pnl"] > 0  # price went down for SHORT

    def test_short_loss(self, tmp_path):
        engine = PaperEngine(initial_capital=10000, state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "SHORT", 100.0, 4.0, "TRENDING", _now_str())
        trade = engine.close_position("BTC", 110.0, _now_str(), "STOP_LOSS")
        assert trade is not None
        assert trade["pnl"] < 0


# ===========================================================================
# Stop loss (5 tests)
# ===========================================================================

class TestStopLoss:
    def test_long_stop_triggered_by_low(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        stop = engine.positions["BTC"]["stop_loss"]  # 90.0
        trade = engine.check_stop_loss("BTC", high=101.0, low=89.0, current_time=_now_str())
        assert trade is not None
        assert trade["exit_reason"] == "STOP_LOSS"
        assert trade["exit_price"] == stop  # exits at stop price, not candle low

    def test_short_stop_triggered_by_high(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "SHORT", 100.0, 4.0, "TRENDING", _now_str())
        stop = engine.positions["BTC"]["stop_loss"]  # 110.0
        trade = engine.check_stop_loss("BTC", high=111.0, low=99.0, current_time=_now_str())
        assert trade is not None
        assert trade["exit_reason"] == "STOP_LOSS"
        assert trade["exit_price"] == stop

    def test_stop_not_triggered_above(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        trade = engine.check_stop_loss("BTC", high=105.0, low=95.0, current_time=_now_str())
        assert trade is None

    def test_stop_exact_touch_triggers(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        stop = engine.positions["BTC"]["stop_loss"]  # 90.0
        trade = engine.check_stop_loss("BTC", high=105.0, low=stop, current_time=_now_str())
        assert trade is not None
        assert trade["exit_reason"] == "STOP_LOSS"

    def test_stop_no_position(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        trade = engine.check_stop_loss("BTC", high=105.0, low=89.0, current_time=_now_str())
        assert trade is None


# ===========================================================================
# Exit triggers (5 tests)
# ===========================================================================

class TestExitTriggers:
    def test_regime_change_exits(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        trade = engine.check_regime_change("BTC", "RANGING", 102.0, _now_str())
        assert trade is not None
        assert trade["exit_reason"] == "REGIME_CHANGE"

    def test_same_regime_no_exit(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        trade = engine.check_regime_change("BTC", "TRENDING", 102.0, _now_str())
        assert trade is None

    def test_signal_reverse_long_to_short(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        trade = engine.check_signal_reverse("BTC", "SHORT", 95.0, _now_str())
        assert trade is not None
        assert trade["exit_reason"] == "SIGNAL_REVERSE"

    def test_signal_reverse_short_to_long(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "SHORT", 100.0, 4.0, "TRENDING", _now_str())
        trade = engine.check_signal_reverse("BTC", "LONG", 105.0, _now_str())
        assert trade is not None
        assert trade["exit_reason"] == "SIGNAL_REVERSE"

    def test_neutral_signal_no_exit(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        trade = engine.check_signal_reverse("BTC", "NEUTRAL", 102.0, _now_str())
        assert trade is None


# ===========================================================================
# Process scan (3 tests)
# ===========================================================================

class TestProcessScan:
    def test_full_open_and_close_cycle(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))

        # Open a LONG position
        sig = _make_signal("LONG", close=100.0, atr=4.0, regime="TRENDING")
        row = _make_row(high=105.0, low=95.0)
        events = engine.process_scan("BTC", sig, row, _now_str())
        assert len(events) == 1
        assert events[0]["type"] == "OPEN"
        assert "BTC" in engine.positions

        # Reverse signal closes position
        sig2 = _make_signal("SHORT", close=105.0, atr=4.0, regime="TRENDING")
        row2 = _make_row(high=106.0, low=104.0)
        events2 = engine.process_scan("BTC", sig2, row2, _now_str())
        # Should close old and open new
        assert any(e.get("exit_reason") == "SIGNAL_REVERSE" for e in events2)
        assert any(e.get("type") == "OPEN" for e in events2)

    def test_stop_loss_priority_over_signal(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))

        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        stop = engine.positions["BTC"]["stop_loss"]  # 90.0

        # Signal says SHORT and candle low hits stop
        sig = _make_signal("SHORT", close=88.0, regime="TRENDING")
        row = _make_row(high=95.0, low=85.0)
        events = engine.process_scan("BTC", sig, row, _now_str())

        # First event should be stop loss exit
        stop_events = [e for e in events if e.get("exit_reason") == "STOP_LOSS"]
        assert len(stop_events) == 1
        assert stop_events[0]["exit_price"] == stop

    def test_independent_multi_coin(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))

        sig_btc = _make_signal("LONG", close=100.0, atr=4.0, regime="TRENDING")
        sig_eth = _make_signal("SHORT", close=2000.0, atr=80.0, regime="RANGING")
        row_btc = _make_row(high=105.0, low=95.0)
        row_eth = _make_row(high=2050.0, low=1950.0)

        engine.process_scan("BTC", sig_btc, row_btc, _now_str())
        engine.process_scan("ETH", sig_eth, row_eth, _now_str())

        assert "BTC" in engine.positions
        assert "ETH" in engine.positions
        assert engine.positions["BTC"]["direction"] == "LONG"
        assert engine.positions["ETH"]["direction"] == "SHORT"


# ===========================================================================
# State persistence (5 tests)
# ===========================================================================

class TestStatePersistence:
    def test_save_load_roundtrip(self, tmp_path):
        sf = str(tmp_path / "state.json")
        engine = PaperEngine(initial_capital=5000, state_file=sf)
        engine.timeframe = "4h"
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        engine.save_state()

        engine2 = PaperEngine(state_file=sf)
        loaded = engine2.load_state()
        assert loaded is True
        assert engine2.initial_capital == 5000
        assert engine2.timeframe == "4h"
        assert "BTC" in engine2.positions

    def test_nonexistent_file_returns_false(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "nope.json"))
        assert engine.load_state() is False

    def test_capital_preserved(self, tmp_path):
        sf = str(tmp_path / "state.json")
        engine = PaperEngine(initial_capital=10000, state_file=sf)
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        cap_after_open = engine.capital
        engine.save_state()

        engine2 = PaperEngine(state_file=sf)
        engine2.load_state()
        assert engine2.capital == cap_after_open

    def test_positions_preserved(self, tmp_path):
        sf = str(tmp_path / "state.json")
        engine = PaperEngine(state_file=sf)
        engine.open_position("BTC", "LONG", 50000.0, 2000.0, "TRENDING", _now_str())
        engine.save_state()

        engine2 = PaperEngine(state_file=sf)
        engine2.load_state()
        assert engine2.positions["BTC"]["direction"] == "LONG"
        assert engine2.positions["BTC"]["entry_price"] == 50000.0

    def test_trades_preserved(self, tmp_path):
        sf = str(tmp_path / "state.json")
        engine = PaperEngine(state_file=sf)
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        engine.close_position("BTC", 110.0, _now_str(), "SIGNAL_REVERSE")
        assert len(engine.trades) == 1
        engine.save_state()

        engine2 = PaperEngine(state_file=sf)
        engine2.load_state()
        assert len(engine2.trades) == 1
        assert engine2.trades[0]["exit_reason"] == "SIGNAL_REVERSE"


# ===========================================================================
# Stats (5 tests)
# ===========================================================================

class TestStats:
    def test_empty_trades_stats(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        stats = engine.get_stats()
        assert stats["total_trades"] == 0
        assert stats["win_rate"] == 0.0

    def test_win_rate(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        # Two winning trades, one losing
        engine.trades = [
            {"pnl": 50.0},
            {"pnl": 30.0},
            {"pnl": -20.0},
        ]
        stats = engine.get_stats()
        assert stats["total_trades"] == 3
        assert abs(stats["win_rate"] - 66.666) < 1.0

    def test_unrealized_pnl_long(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        pnl = engine.get_unrealized_pnl("BTC", 110.0)
        size = engine.positions["BTC"]["size"]
        assert abs(pnl - 10.0 * size) < 0.01

    def test_unrealized_pnl_short(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "SHORT", 100.0, 4.0, "TRENDING", _now_str())
        pnl = engine.get_unrealized_pnl("BTC", 90.0)
        size = engine.positions["BTC"]["size"]
        assert abs(pnl - 10.0 * size) < 0.01

    def test_equity_snapshot(self, tmp_path):
        engine = PaperEngine(initial_capital=10000, state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        engine.snapshot_equity({"BTC": 105.0}, _now_str())
        assert len(engine.equity_snapshots) == 1
        assert engine.equity_snapshots[0]["equity"] > 0


# ===========================================================================
# CLI / paper_trader.py (4 tests)
# ===========================================================================

class TestCLI:
    def test_default_args(self):
        from paper_trader import parse_args
        args = parse_args(["BTC"])
        assert args.coins == ["BTC"]
        assert args.timeframe == "1h"
        assert args.interval == 5
        assert args.capital == 10000
        assert args.state_file == "paper_state.json"
        assert args.reset is False

    def test_custom_args(self):
        from paper_trader import parse_args
        args = parse_args([
            "SOL", "ETH", "--timeframe", "4h", "--interval", "10",
            "--capital", "5000", "--state-file", "custom.json",
        ])
        assert args.coins == ["SOL", "ETH"]
        assert args.timeframe == "4h"
        assert args.interval == 10
        assert args.capital == 5000
        assert args.state_file == "custom.json"

    def test_reset_flag(self):
        from paper_trader import parse_args
        args = parse_args(["BTC", "--reset"])
        assert args.reset is True

    def test_no_coins_exits(self):
        from paper_trader import parse_args
        with pytest.raises(SystemExit):
            parse_args([])


# ===========================================================================
# Trade log CSV (2 tests)
# ===========================================================================

class TestTradeLog:
    def test_log_creates_csv(self, tmp_path):
        from paper_trader import log_trade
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
        from paper_trader import log_trade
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


# ===========================================================================
# Edge cases (4 tests)
# ===========================================================================

class TestEdgeCases:
    def test_close_nonexistent_position(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        trade = engine.close_position("BTC", 100.0, _now_str(), "TEST")
        assert trade is None

    def test_process_scan_neutral_no_open(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        sig = _make_signal("NEUTRAL", close=100.0, atr=4.0)
        row = _make_row()
        events = engine.process_scan("BTC", sig, row, _now_str())
        assert events == []
        assert "BTC" not in engine.positions

    def test_process_scan_nan_atr_no_open(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        sig = _make_signal("LONG", close=100.0, atr=float("nan"))
        row = _make_row()
        events = engine.process_scan("BTC", sig, row, _now_str())
        assert events == []

    def test_corrupted_state_returns_false(self, tmp_path):
        sf = tmp_path / "bad.json"
        sf.write_text("{invalid json!!!")
        engine = PaperEngine(state_file=str(sf))
        assert engine.load_state() is False


# ===========================================================================
# Take profit (2 tests)
# ===========================================================================

class TestTakeProfit:
    def test_take_profit_long_hit(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        tp = engine.positions["BTC"]["take_profit"]
        # TP = 100 + (4*2.5)*2 = 100 + 20 = 120
        assert abs(tp - 120.0) < 0.01
        trade = engine.check_take_profit("BTC", high=121.0, low=99.0, current_time=_now_str())
        assert trade is not None
        assert trade["exit_reason"] == "TAKE_PROFIT"
        assert trade["exit_price"] == tp

    def test_take_profit_short_hit(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "SHORT", 100.0, 4.0, "TRENDING", _now_str())
        tp = engine.positions["BTC"]["take_profit"]
        # TP = 100 - (4*2.5)*2 = 100 - 20 = 80
        assert abs(tp - 80.0) < 0.01
        trade = engine.check_take_profit("BTC", high=101.0, low=79.0, current_time=_now_str())
        assert trade is not None
        assert trade["exit_reason"] == "TAKE_PROFIT"
        assert trade["exit_price"] == tp

    def test_take_profit_not_hit(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        trade = engine.check_take_profit("BTC", high=115.0, low=99.0, current_time=_now_str())
        assert trade is None


# ===========================================================================
# Trailing stop (3 tests)
# ===========================================================================

class TestTrailingStop:
    def test_trailing_stop_activates(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        pos = engine.positions["BTC"]
        original_stop = pos["stop_loss"]  # 90.0

        # Price moves up 1 ATR (4.0) -> activation threshold met
        updated = engine.update_trailing_stop("BTC", high=104.5, low=100.0)
        assert updated is True
        assert pos["trailing_active"] is True
        # New stop = 104.5 - 1.5*4 = 98.5
        assert pos["stop_loss"] > original_stop

    def test_trailing_stop_no_regression(self, tmp_path):
        """Trailing stop should never move backward."""
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())

        # Activate trailing: high = 105 (profit = 5 > 1*4=4 activation)
        engine.update_trailing_stop("BTC", high=105.0, low=100.0)
        stop_after_first = engine.positions["BTC"]["stop_loss"]

        # Price drops: should NOT lower the stop
        engine.update_trailing_stop("BTC", high=103.0, low=100.0)
        stop_after_drop = engine.positions["BTC"]["stop_loss"]
        assert stop_after_drop >= stop_after_first

    def test_trailing_stop_not_active_below_threshold(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        original_stop = engine.positions["BTC"]["stop_loss"]  # 90.0

        # Price barely moves (0.5 ATR profit)
        updated = engine.update_trailing_stop("BTC", high=102.0, low=100.0)
        assert updated is False
        assert engine.positions["BTC"]["stop_loss"] == original_stop


# ===========================================================================
# Soft regime change (2 tests)
# ===========================================================================

class TestSoftRegimeChange:
    def test_regime_change_soft_profitable_keeps(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        # Price is profitable at 110 — regime changes
        trade = engine.check_regime_change_soft(
            "BTC", "RANGING", 110.0, _now_str(), atr=4.0)
        assert trade is None  # should NOT close
        assert "BTC" in engine.positions
        # Regime should be updated
        assert engine.positions["BTC"]["regime"] == "RANGING"
        # Stop should be tightened: 110 - 4*1.5 = 104.0
        assert engine.positions["BTC"]["stop_loss"] > 90.0

    def test_regime_change_soft_losing_exits(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        # Price is losing at 95 — regime changes
        trade = engine.check_regime_change_soft(
            "BTC", "RANGING", 95.0, _now_str(), atr=4.0)
        assert trade is not None
        assert trade["exit_reason"] == "REGIME_CHANGE"
        assert "BTC" not in engine.positions


# ===========================================================================
# Strength gate (2 tests)
# ===========================================================================

class TestStrengthGate:
    def test_strength_gate_blocks_weak(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        # Strength 10 in TRENDING (min=30) — should block
        sig = _make_signal("LONG", strength=10, close=100.0, atr=4.0, regime="TRENDING")
        row = _make_row(high=105.0, low=95.0)
        events = engine.process_scan("BTC", sig, row, _now_str())
        assert events == []
        assert "BTC" not in engine.positions

    def test_strength_gate_allows_strong(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        # Strength 50 in TRENDING (min=30) — should allow
        sig = _make_signal("LONG", strength=50, close=100.0, atr=4.0, regime="TRENDING")
        row = _make_row(high=105.0, low=95.0)
        events = engine.process_scan("BTC", sig, row, _now_str())
        assert any(e.get("type") == "OPEN" for e in events)
        assert "BTC" in engine.positions


# ===========================================================================
# Cooldown (2 tests)
# ===========================================================================

class TestCooldown:
    def test_cooldown_blocks_reentry(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        # Open and close with a loss to trigger cooldown
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        engine.close_position("BTC", 90.0, _now_str(), "STOP_LOSS")  # loss
        assert engine.cooldown_remaining.get("BTC", 0) > 0

        # Next scan: try to open — should be blocked
        sig = _make_signal("LONG", strength=50, close=95.0, atr=4.0, regime="TRENDING")
        row = _make_row(high=96.0, low=94.0)
        events = engine.process_scan("BTC", sig, row, _now_str())
        assert events == []
        assert "BTC" not in engine.positions

    def test_cooldown_expires(self, tmp_path):
        engine = PaperEngine(state_file=str(tmp_path / "s.json"))
        engine.open_position("BTC", "LONG", 100.0, 4.0, "TRENDING", _now_str())
        engine.close_position("BTC", 90.0, _now_str(), "STOP_LOSS")  # loss

        # Tick cooldown 3 times (COOLDOWN_SCANS_AFTER_LOSS=3)
        # First scan ticks once (process_scan calls tick_cooldown)
        sig = _make_signal("NEUTRAL", close=95.0, atr=4.0, regime="TRENDING")
        row = _make_row()
        engine.process_scan("BTC", sig, row, _now_str())  # tick 1
        engine.process_scan("BTC", sig, row, _now_str())  # tick 2
        engine.process_scan("BTC", sig, row, _now_str())  # tick 3

        assert engine.cooldown_remaining.get("BTC", 0) == 0

        # Now should be able to open
        sig2 = _make_signal("LONG", strength=50, close=95.0, atr=4.0, regime="TRENDING")
        events = engine.process_scan("BTC", sig2, row, _now_str())
        assert any(e.get("type") == "OPEN" for e in events)


# ===========================================================================
# State v2 backward compat (1 test)
# ===========================================================================

class TestStateV2:
    def test_state_v2_loads_v1(self, tmp_path):
        """v1 state (no cooldown/prev_regimes) should load fine with defaults."""
        sf = tmp_path / "v1.json"
        v1_state = {
            "version": 1,
            "started_at": "2026-02-08T00:00:00Z",
            "timeframe": "1h",
            "initial_capital": 10000,
            "capital": 9950.0,
            "positions": {},
            "trades": [],
            "equity_snapshots": [],
        }
        sf.write_text(json.dumps(v1_state))

        engine = PaperEngine(state_file=str(sf))
        loaded = engine.load_state()
        assert loaded is True
        assert engine.capital == 9950.0
        assert engine.cooldown_remaining == {}
        assert engine.prev_regimes == {}
