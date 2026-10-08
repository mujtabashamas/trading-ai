"""Paper trading engine — simulated position management and PnL tracking.

Ports trade execution logic from BacktestEngine (adaptive_strategy/backtest.py)
from batch-over-DataFrame to per-scan live processing.
"""

import json
import os
import tempfile
from datetime import datetime, timezone

from adaptive_strategy.config import (
    POSITION_SIZE_PCT, COMMISSION_PCT, ATR_MULTIPLIER,
    MIN_STRENGTH_TRENDING, MIN_STRENGTH_RANGING,
    COOLDOWN_SCANS_AFTER_LOSS,
    TAKE_PROFIT_RR_RATIO,
    TRAILING_STOP_ACTIVATION_ATR, TRAILING_STOP_ATR_DISTANCE,
    TIGHTENED_STOP_ATR_MULTIPLIER,
    SHORT_TIMEFRAMES,
    get_coin_param,
)


class PaperEngine:
    """Manages simulated positions, tracks PnL, persists state to JSON."""

    def __init__(self, initial_capital=10000, state_file="paper_state.json",
                 coin=None, timeframe=None):
        self.initial_capital = initial_capital
        self.capital = initial_capital
        self.state_file = state_file
        self.coin = coin            # identity for MongoDB persistence
        self.timeframe = timeframe  # identity for MongoDB persistence
        self.positions = {}   # coin -> position dict
        self.trades = []      # completed trades
        self.equity_snapshots = []
        self.started_at = datetime.now(timezone.utc).isoformat()
        self.cooldown_remaining = {}  # coin -> scans left
        self.prev_regimes = {}        # coin -> last detected regime

    # -- Position management --------------------------------------------------

    def _kelly_position_size_pct(self, base_pct: float) -> float:
        """Compute position size using Half-Kelly based on historical trades.

        Falls back to base_pct when insufficient trade history.
        Half-Kelly is used for crypto volatility safety.
        """
        if len(self.trades) < 20:
            return base_pct  # Not enough history, use default

        wins = [t for t in self.trades if t["pnl"] > 0]
        losses = [t for t in self.trades if t["pnl"] <= 0]

        if not wins or not losses:
            return base_pct

        win_rate = len(wins) / len(self.trades)
        avg_win = sum(t["pnl"] for t in wins) / len(wins)
        avg_loss = abs(sum(t["pnl"] for t in losses) / len(losses))

        if avg_loss == 0:
            return base_pct

        rr_ratio = avg_win / avg_loss
        # Full Kelly: f = (W * R - L) / R where W=win_rate, L=loss_rate, R=avg_win/avg_loss
        full_kelly = (win_rate * rr_ratio - (1 - win_rate)) / rr_ratio

        if full_kelly <= 0:
            return base_pct * 0.5  # Negative Kelly = reduce size

        # Half-Kelly for safety
        half_kelly = full_kelly * 0.5

        # Clamp: never exceed 2x base or go below 0.25x base
        return max(base_pct * 0.25, min(half_kelly, base_pct * 2.0))

    def open_position(self, coin, direction, close, atr, regime, current_time,
                      take_profit=None, signal_result=None):
        """Open a new position for a coin. Returns position dict or None."""
        if coin in self.positions:
            return None
        if atr is None or atr <= 0:
            return None

        is_short = self.timeframe in SHORT_TIMEFRAMES if self.timeframe else False
        if is_short:
            pos_pct = get_coin_param(coin, "VOL_POSITION_SIZE_PCT", self.timeframe)
            atr_mult = get_coin_param(coin, "VOL_ATR_MULTIPLIER", self.timeframe)
            tp_ratio = get_coin_param(coin, "VOL_TAKE_PROFIT_RR", self.timeframe)
        else:
            pos_pct = POSITION_SIZE_PCT
            atr_mult = ATR_MULTIPLIER
            tp_ratio = TAKE_PROFIT_RR_RATIO

        kelly_pct = self._kelly_position_size_pct(pos_pct)
        risk_amount = self.capital * kelly_pct
        size = risk_amount / (atr * atr_mult)

        if direction == "LONG":
            stop = close - atr * atr_mult
        else:
            stop = close + atr * atr_mult

        # Compute take profit if not provided
        if take_profit is None:
            risk = atr * atr_mult
            if direction == "LONG":
                take_profit = close + risk * tp_ratio
            else:
                take_profit = close - risk * tp_ratio

        commission = close * size * COMMISSION_PCT
        self.capital -= commission

        ts = current_time if isinstance(current_time, str) else current_time.isoformat()

        position = {
            "direction": direction,
            "entry_price": close,
            "size": size,
            "stop_loss": stop,
            "take_profit": take_profit,
            "best_price": close,
            "entry_atr": atr,
            "trailing_active": False,
            "regime": regime,
            "entry_time": ts,
            "commission": commission,
        }
        # Store squeeze trailing activation multiplier if squeeze is active
        if signal_result and signal_result.get("squeeze_active"):
            position["squeeze_trailing_mult"] = get_coin_param(
                coin, "SQUEEZE_TRAILING_ACTIVATION_MULT")
        self.positions[coin] = position
        self._sync_position_to_db(coin, position)
        self.save_state()
        return position

    def close_position(self, coin, exit_price, exit_time, reason):
        """Close an existing position. Returns trade dict or None."""
        if coin not in self.positions:
            return None

        position = self.positions.pop(coin)
        ts = exit_time if isinstance(exit_time, str) else exit_time.isoformat()

        if position["direction"] == "LONG":
            raw_pnl = (exit_price - position["entry_price"]) * position["size"]
        else:
            raw_pnl = (position["entry_price"] - exit_price) * position["size"]

        exit_commission = exit_price * position["size"] * COMMISSION_PCT
        pnl = raw_pnl - exit_commission - position["commission"]
        self.capital += pnl

        # Set cooldown on losing trade
        if pnl <= 0:
            self.cooldown_remaining[coin] = COOLDOWN_SCANS_AFTER_LOSS

        trade = {
            "coin": coin,
            "direction": position["direction"],
            "regime": position["regime"],
            "entry_time": position["entry_time"],
            "entry_price": position["entry_price"],
            "exit_time": ts,
            "exit_price": exit_price,
            "size": position["size"],
            "pnl": pnl,
            "exit_reason": reason,
            "highest_price": position.get("best_price"),
        }
        self.trades.append(trade)
        self._remove_position_from_db(coin)
        self.save_state()
        return trade

    def check_stop_loss(self, coin, high, low, current_time):
        """Check if stop loss was hit using candle high/low. Returns trade or None."""
        if coin not in self.positions:
            return None

        pos = self.positions[coin]
        if pos["direction"] == "LONG" and low <= pos["stop_loss"]:
            return self.close_position(coin, pos["stop_loss"], current_time, "STOP_LOSS")
        elif pos["direction"] == "SHORT" and high >= pos["stop_loss"]:
            return self.close_position(coin, pos["stop_loss"], current_time, "STOP_LOSS")
        return None

    def check_take_profit(self, coin, high, low, current_time):
        """Check if take profit was hit. Returns trade or None."""
        if coin not in self.positions:
            return None

        pos = self.positions[coin]
        tp = pos.get("take_profit")
        if tp is None:
            return None

        if pos["direction"] == "LONG" and high >= tp:
            return self.close_position(coin, tp, current_time, "TAKE_PROFIT")
        elif pos["direction"] == "SHORT" and low <= tp:
            return self.close_position(coin, tp, current_time, "TAKE_PROFIT")
        return None

    def update_trailing_stop(self, coin, high, low):
        """Update trailing stop based on price movement.

        Activates after price moves TRAILING_STOP_ACTIVATION_ATR * ATR in profit.
        Once active, trails at TRAILING_STOP_ATR_DISTANCE * ATR behind best price.
        Returns True if trailing stop was updated.
        """
        if coin not in self.positions:
            return False

        pos = self.positions[coin]
        entry_atr = pos.get("entry_atr")
        if entry_atr is None or entry_atr <= 0:
            return False

        direction = pos["direction"]
        entry = pos["entry_price"]

        # Update best price
        if direction == "LONG":
            if high > pos["best_price"]:
                pos["best_price"] = high
        else:
            if low < pos["best_price"]:
                pos["best_price"] = low

        best = pos["best_price"]
        # Squeeze positions activate trailing stop earlier (catch more of the move)
        squeeze_mult = pos.get("squeeze_trailing_mult", 1.0)
        activation_distance = TRAILING_STOP_ACTIVATION_ATR * entry_atr * squeeze_mult

        # Check activation
        if direction == "LONG":
            profit_from_entry = best - entry
        else:
            profit_from_entry = entry - best

        if profit_from_entry < activation_distance:
            return False

        # Trailing is active
        pos["trailing_active"] = True
        trail_distance = TRAILING_STOP_ATR_DISTANCE * entry_atr

        if direction == "LONG":
            new_stop = best - trail_distance
            if new_stop > pos["stop_loss"]:
                pos["stop_loss"] = new_stop
                return True
        else:
            new_stop = best + trail_distance
            if new_stop < pos["stop_loss"]:
                pos["stop_loss"] = new_stop
                return True

        return False

    def check_regime_change_soft(self, coin, new_regime, close, current_time, atr):
        """Soft regime change: exit losers immediately, tighten stop for winners.

        Returns trade dict if position was closed, None otherwise.
        """
        if coin not in self.positions:
            return None
        pos = self.positions[coin]
        if pos["regime"] == new_regime:
            return None

        # Regime has changed — check if position is profitable
        if pos["direction"] == "LONG":
            unrealized = close - pos["entry_price"]
        else:
            unrealized = pos["entry_price"] - close

        if unrealized <= 0:
            # Losing position: exit immediately
            return self.close_position(coin, close, current_time, "REGIME_CHANGE")

        # Profitable position: tighten stop, update regime, keep open
        if atr is not None and atr > 0:
            tight_distance = atr * TIGHTENED_STOP_ATR_MULTIPLIER
            if pos["direction"] == "LONG":
                new_stop = close - tight_distance
                if new_stop > pos["stop_loss"]:
                    pos["stop_loss"] = new_stop
            else:
                new_stop = close + tight_distance
                if new_stop < pos["stop_loss"]:
                    pos["stop_loss"] = new_stop

        pos["regime"] = new_regime
        self.save_state()
        return None

    def check_regime_change(self, coin, new_regime, close, current_time):
        """Exit if regime changed since entry. Returns trade or None.

        Legacy method kept for backward compatibility.
        """
        if coin not in self.positions:
            return None
        if self.positions[coin]["regime"] != new_regime:
            return self.close_position(coin, close, current_time, "REGIME_CHANGE")
        return None

    def check_signal_reverse(self, coin, new_signal, close, current_time):
        """Exit if signal reversed (LONG->SHORT or SHORT->LONG). Returns trade or None."""
        if coin not in self.positions:
            return None
        pos_dir = self.positions[coin]["direction"]
        if (pos_dir == "LONG" and new_signal == "SHORT") or \
           (pos_dir == "SHORT" and new_signal == "LONG"):
            return self.close_position(coin, close, current_time, "SIGNAL_REVERSE")
        return None

    def check_strength_gate(self, signal, strength, regime):
        """Check if signal strength meets minimum threshold for the regime.

        Returns True if the signal should be allowed through.
        """
        if signal not in ("LONG", "SHORT"):
            return False
        min_strength = (MIN_STRENGTH_TRENDING if regime == "TRENDING"
                        else MIN_STRENGTH_RANGING)
        return strength >= min_strength

    def check_cooldown(self, coin):
        """Check if coin is in cooldown. Returns True if entry is blocked."""
        return self.cooldown_remaining.get(coin, 0) > 0

    def tick_cooldown(self, coin):
        """Decrement cooldown counter for a coin."""
        if coin in self.cooldown_remaining and self.cooldown_remaining[coin] > 0:
            self.cooldown_remaining[coin] -= 1
            if self.cooldown_remaining[coin] <= 0:
                del self.cooldown_remaining[coin]

    # -- Main entry point per scan --------------------------------------------

    def process_scan(self, coin, signal_result, df_row, current_time):
        """Process one scan for a coin. Returns list of trade events (dicts).

        Priority order:
          IF position exists:
            1. Update trailing stop
            2. Check take profit
            3. Check stop loss
            4. Check regime change (soft)
            5. Check signal reverse
          IF no position AND signal actionable:
            6. Cooldown check -> strength gate -> open position
        """
        events = []
        close = signal_result["close"]
        regime = signal_result["regime"]
        signal = signal_result["signal"]
        strength = signal_result.get("strength", 0)
        atr = signal_result.get("indicators", {}).get("atr", None)
        take_profit = signal_result.get("take_profit", None)
        high = df_row["high"] if df_row is not None else close
        low = df_row["low"] if df_row is not None else close

        # Tick cooldown each scan
        self.tick_cooldown(coin)

        # 1. If position exists, check exits in priority order
        if coin in self.positions:
            # a. Update trailing stop
            self.update_trailing_stop(coin, high, low)

            # b. Stop loss (highest priority — checked before TP for conservative sim)
            trade = self.check_stop_loss(coin, high, low, current_time)
            if trade:
                events.append(trade)
            # c. Take profit
            elif coin in self.positions:
                trade = self.check_take_profit(coin, high, low, current_time)
                if trade:
                    events.append(trade)
                # d. Regime change (soft)
                elif coin in self.positions:
                    trade = self.check_regime_change_soft(
                        coin, regime, close, current_time, atr)
                    if trade:
                        events.append(trade)
                    # e. Signal reverse
                    elif coin in self.positions:
                        trade = self.check_signal_reverse(
                            coin, signal, close, current_time)
                        if trade:
                            events.append(trade)

        # 2. Open new position if none and signal is actionable
        if coin not in self.positions and signal in ("LONG", "SHORT"):
            if atr is not None and not _is_nan(atr) and atr > 0:
                # Cooldown gate
                if self.check_cooldown(coin):
                    pass  # blocked by cooldown
                # Strength gate
                elif not self.check_strength_gate(signal, strength, regime):
                    pass  # blocked by low strength
                else:
                    pos = self.open_position(
                        coin, signal, close, atr, regime, current_time,
                        take_profit=take_profit,
                        signal_result=signal_result)
                    if pos:
                        events.append({
                            "type": "OPEN",
                            "coin": coin,
                            "direction": signal,
                            "entry_price": close,
                            "size": pos["size"],
                            "stop_loss": pos["stop_loss"],
                            "take_profit": pos.get("take_profit"),
                            "regime": regime,
                        })

        return events

    # -- Equity & stats -------------------------------------------------------

    def get_unrealized_pnl(self, coin, current_price):
        """Calculate unrealized PnL for a single position."""
        if coin not in self.positions:
            return 0.0
        pos = self.positions[coin]
        if pos["direction"] == "LONG":
            return (current_price - pos["entry_price"]) * pos["size"]
        else:
            return (pos["entry_price"] - current_price) * pos["size"]

    def get_total_unrealized_pnl(self, prices):
        """Sum unrealized PnL across all positions. prices: {coin: current_price}."""
        return sum(
            self.get_unrealized_pnl(coin, prices.get(coin, pos["entry_price"]))
            for coin, pos in self.positions.items()
        )

    def snapshot_equity(self, prices, current_time):
        """Record an equity snapshot for tracking."""
        unrealized = self.get_total_unrealized_pnl(prices)
        ts = current_time if isinstance(current_time, str) else current_time.isoformat()
        self.equity_snapshots.append({
            "time": ts,
            "equity": self.capital + unrealized,
        })

    def get_stats(self):
        """Compute session statistics from completed trades."""
        total = len(self.trades)
        if total == 0:
            return {
                "total_trades": 0,
                "win_rate": 0.0,
                "avg_win": 0.0,
                "avg_loss": 0.0,
                "max_drawdown_pct": 0.0,
                "profit_factor": 0.0,
                "total_pnl": 0.0,
            }

        wins = [t for t in self.trades if t["pnl"] > 0]
        losses = [t for t in self.trades if t["pnl"] <= 0]
        win_rate = len(wins) / total * 100

        avg_win = sum(t["pnl"] for t in wins) / len(wins) if wins else 0.0
        avg_loss = sum(t["pnl"] for t in losses) / len(losses) if losses else 0.0

        gross_profit = sum(t["pnl"] for t in wins) if wins else 0.0
        gross_loss = abs(sum(t["pnl"] for t in losses)) if losses else 0.0
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float("inf")

        # Max drawdown from equity snapshots
        max_dd = 0.0
        peak = self.initial_capital
        for snap in self.equity_snapshots:
            eq = snap["equity"]
            if eq > peak:
                peak = eq
            dd = (peak - eq) / peak * 100 if peak > 0 else 0
            if dd > max_dd:
                max_dd = dd

        total_pnl = sum(t["pnl"] for t in self.trades)

        return {
            "total_trades": total,
            "win_rate": win_rate,
            "avg_win": avg_win,
            "avg_loss": avg_loss,
            "max_drawdown_pct": max_dd,
            "profit_factor": profit_factor,
            "total_pnl": total_pnl,
        }

    # -- MongoDB position sync ------------------------------------------------

    def _sync_position_to_db(self, coin, position):
        """Sync an open position to MongoDB (best-effort)."""
        if self.coin is None or self.timeframe is None:
            return
        try:
            from db import upsert_position
            upsert_position(self.coin, self.timeframe, position)
        except Exception as e:
            print(f"[engine] MongoDB position sync error: {e}")

    def _remove_position_from_db(self, coin):
        """Remove a closed position from MongoDB (best-effort)."""
        if self.coin is None or self.timeframe is None:
            return
        try:
            from db import remove_position
            remove_position(self.coin, self.timeframe)
        except Exception as e:
            print(f"[engine] MongoDB position remove error: {e}")

    # -- State persistence ----------------------------------------------------

    def _build_state_dict(self):
        """Build the state dictionary for persistence."""
        return {
            "version": 2,
            "started_at": self.started_at,
            "coin": self.coin,
            "timeframe": self.timeframe,
            "initial_capital": self.initial_capital,
            "capital": self.capital,
            "positions": self.positions,
            "trades": self.trades,
            "equity_snapshots": self.equity_snapshots,
            "cooldown_remaining": self.cooldown_remaining,
            "prev_regimes": self.prev_regimes,
        }

    def _apply_state_dict(self, state):
        """Apply a state dictionary to this engine."""
        self.started_at = state.get("started_at", self.started_at)
        self.timeframe = state.get("timeframe", self.timeframe)
        self.coin = state.get("coin", self.coin)
        self.initial_capital = state.get("initial_capital", self.initial_capital)
        self.capital = state.get("capital", self.capital)
        self.positions = state.get("positions", {})
        self.trades = state.get("trades", [])
        self.equity_snapshots = state.get("equity_snapshots", [])
        self.cooldown_remaining = state.get("cooldown_remaining", {})
        self.prev_regimes = state.get("prev_regimes", {})

    def save_state(self):
        """Persist state to JSON file AND MongoDB (dual-write)."""
        state = self._build_state_dict()

        # JSON write (atomic: temp → replace)
        dir_name = os.path.dirname(os.path.abspath(self.state_file))
        try:
            fd, tmp_path = tempfile.mkstemp(dir=dir_name, suffix=".tmp")
            with os.fdopen(fd, "w") as f:
                json.dump(state, f, indent=2, default=str)
            os.replace(tmp_path, self.state_file)
        except OSError:
            with open(self.state_file, "w") as f:
                json.dump(state, f, indent=2, default=str)

        # MongoDB write (best-effort)
        if self.coin is not None and self.timeframe is not None:
            try:
                from db import save_engine_state
                save_engine_state(self.coin, self.timeframe, state)
            except Exception as e:
                print(f"[engine] MongoDB state save error: {e}")

    def load_state_from_db(self):
        """Load state from MongoDB. Returns True if loaded successfully."""
        if self.coin is None or self.timeframe is None:
            return False
        try:
            from db import load_engine_state
            state = load_engine_state(self.coin, self.timeframe)
            if not state:
                return False
            self._apply_state_dict(state)
            return True
        except Exception as e:
            print(f"[engine] MongoDB state load error: {e}")
            return False

    def load_state(self):
        """Load state from MongoDB first, then JSON fallback.

        Handles both v1 (no cooldown/prev_regimes) and v2 state files.
        Returns True if loaded successfully from either source.
        """
        # Try MongoDB first
        if self.load_state_from_db():
            print(f"[engine] Resumed from MongoDB ({self.coin} {self.timeframe})")
            return True

        # Fallback to JSON
        if not os.path.exists(self.state_file):
            return False
        try:
            with open(self.state_file, "r") as f:
                state = json.load(f)
            self._apply_state_dict(state)
            print(f"[engine] Resumed from JSON ({self.state_file})")
            return True
        except (json.JSONDecodeError, KeyError):
            return False


def _is_nan(value):
    """Check if a value is NaN (works for float and pandas NA)."""
    try:
        return value != value  # NaN != NaN
    except (TypeError, ValueError):
        return False
