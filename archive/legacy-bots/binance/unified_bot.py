#!/usr/bin/env python3
"""Unified Trading Bot — signal generation + paper trading in one process.

Combines bot.py (signal broadcasting) and paper_trader.py (paper trading)
into a single staggered-scan loop. Each (coin, timeframe) pair scans at
its own interval, and a PaperEngine manages positions for each pair.

Usage:
    python3 unified_bot.py
    python3 unified_bot.py --capital 5000
    python3 unified_bot.py --reset
"""

import argparse
import csv
import os
import signal
import sys
import time
from datetime import datetime, timezone

from adaptive_strategy.config import (
    KLINE_LIMIT, TRADING_PAIRS, SHORT_TIMEFRAMES,
    RSI_1M_BLOCK_OVERBOUGHT, RSI_1M_BLOCK_OVERSOLD, RSI_1M_KLINE_LIMIT,
    MIN_STRENGTH_TRENDING, MIN_STRENGTH_RANGING, VOL_MIN_STRENGTH,
    MARKET_REFRESH_INTERVAL, TREND_FILTER_MIN_GAP_PCT,
    POSITION_SIZE_PCT,
)
from adaptive_strategy.indicators import add_all_indicators, add_rsi
from adaptive_strategy.signals import (
    evaluate_signals, check_higher_tf_trend,
    check_caution_exit, check_late_entry,
)
from binance_data.data_fetcher import fetch_klines
from market_data.context import MarketContext, fetch_market_context
from notifications.slack import (
    notify_signal_change, notify_trade_open, notify_trade_close,
    notify_caution_exit, notify_late_entry, notify_trailing_stop,
)
from paper_trading.engine import PaperEngine
from db import insert_signal, insert_tracker_signal, ensure_indexes, close_signal_by_coin_tf, ensure_open_trade_in_db, update_open_trade_prices, is_mongo_configured, insert_alert

# ANSI colors
C = {
    "LONG": "\033[92m", "SHORT": "\033[91m", "NEUTRAL": "\033[93m",
    "R": "\033[0m", "D": "\033[2m", "B": "\033[1m",
}


# ---------------------------------------------------------------------------
# Portfolio heat monitor (cross-pair risk exposure)
# ---------------------------------------------------------------------------

class PortfolioHeatMonitor:
    """Tracks total portfolio risk exposure across all open positions.

    Prevents overexposure when multiple correlated assets signal simultaneously.
    """
    MAX_HEAT = 0.06  # 6% max total portfolio risk

    # Correlation groups — reduce size when correlated assets are open
    CORR_GROUPS = [
        {"BTC", "ETH"},        # high correlation
        {"BTC", "ETH", "SOL"}, # moderate correlation
        {"flx:GOLD", "flx:SILVER"},  # commodity correlation
    ]

    def __init__(self):
        self._open_risks = {}  # (coin, tf) -> risk_pct

    def update(self, coin, tf, risk_pct):
        """Record risk for an open position."""
        self._open_risks[(coin, tf)] = risk_pct

    def remove(self, coin, tf):
        """Remove closed position from heat tracker."""
        self._open_risks.pop((coin, tf), None)

    def total_heat(self) -> float:
        return sum(self._open_risks.values())

    def can_open(self) -> bool:
        """Returns False if portfolio is already at max heat."""
        return self.total_heat() < self.MAX_HEAT

    def open_coins(self) -> set:
        return {k[0] for k in self._open_risks}

    def corr_penalty(self, new_coin: str) -> float:
        """Returns size multiplier (0.5-1.0) based on correlated positions open."""
        open_coins = self.open_coins()
        for group in self.CORR_GROUPS:
            if new_coin in group:
                overlap = group & open_coins
                if overlap:
                    return 0.5  # Reduce size 50% when correlated asset already open
        return 1.0


# ---------------------------------------------------------------------------
# Signal tracker (deduplication for Slack/MongoDB alerts)
# ---------------------------------------------------------------------------

class SignalTracker:
    """Tracks last signal per (coin, tf) to suppress duplicate alerts."""

    def __init__(self, threshold=10):
        self._last = {}
        self._caution_sent = {}   # (coin, tf) -> level last sent
        self._trailing_sent = {}  # (coin, tf) -> last stop value notified

    def has_changed(self, coin, tf, signal, strength):
        key = (coin, tf)
        prev = self._last.get(key)
        if prev is None:
            return True
        if signal != prev["signal"]:
            return True
        if abs(strength - prev["strength"]) >= 10:
            return True
        return False

    def update(self, coin, tf, signal, strength):
        self._last[(coin, tf)] = {"signal": signal, "strength": strength}

    def should_send_caution(self, coin, tf, level):
        """Returns True if we should send this caution level (dedup)."""
        key = (coin, tf)
        prev = self._caution_sent.get(key)
        if prev is None or (prev == "WARNING" and level == "DANGER"):
            return True
        return False

    def mark_caution_sent(self, coin, tf, level):
        self._caution_sent[(coin, tf)] = level

    def clear_caution(self, coin, tf):
        self._caution_sent.pop((coin, tf), None)

    def should_send_trailing(self, coin, tf, new_stop):
        """Returns True if trailing stop changed enough to notify."""
        key = (coin, tf)
        prev = self._trailing_sent.get(key)
        if prev is None:
            return True
        # Only notify if stop moved by at least 0.5%
        if prev > 0 and abs(new_stop - prev) / prev >= 0.005:
            return True
        return False

    def mark_trailing_sent(self, coin, tf, new_stop):
        self._trailing_sent[(coin, tf)] = new_stop

    def clear_trailing(self, coin, tf):
        self._trailing_sent.pop((coin, tf), None)


# ---------------------------------------------------------------------------
# 1-minute RSI confirmation gate (for long TF entries)
# ---------------------------------------------------------------------------

def check_1m_rsi_block(coin, signal_dir):
    """Check if 1m RSI contradicts the signal direction.
    Returns (blocked, rsi_value)."""
    try:
        df_1m = fetch_klines(coin, "1m", limit=RSI_1M_KLINE_LIMIT)
        if df_1m.empty or len(df_1m) < 15:
            return False, None
        df_1m = add_rsi(df_1m)
        rsi = df_1m["rsi"].iloc[-1]
        if rsi != rsi:
            return False, None
        if signal_dir == "LONG" and rsi > RSI_1M_BLOCK_OVERBOUGHT:
            return True, rsi
        if signal_dir == "SHORT" and rsi < RSI_1M_BLOCK_OVERSOLD:
            return True, rsi
        return False, rsi
    except Exception:
        return False, None


# ---------------------------------------------------------------------------
# Core: scan + trade for a single (coin, timeframe) pair
# ---------------------------------------------------------------------------

def scan_pair(coin, timeframe, engine, prev_regimes, tracker,
              market_ctx=None, heat_monitor=None):
    """Run one scan cycle for a (coin, tf) pair.

    1. Fetch data + evaluate signal
    2. Apply confirmation gates
    3. Broadcast signal changes (Slack + MongoDB)
    4. Execute paper trades via PaperEngine
    5. Return current price for equity tracking
    """
    df = fetch_klines(coin, timeframe, limit=KLINE_LIMIT)
    if df.empty:
        return None

    df = add_all_indicators(df)
    prev_regime = prev_regimes.get((coin, timeframe))
    result = evaluate_signals(df, prev_regime=prev_regime,
                              timeframe=timeframe, coin=coin,
                              market_context=market_ctx)
    prev_regimes[(coin, timeframe)] = result["regime"]

    latest_row = df.iloc[-1]
    close = result["close"]
    now = datetime.now(timezone.utc)

    sig = result["signal"]
    strength = result["strength"]
    regime = result["regime"]
    indicators = result.get("indicators", {})

    # --- Confirmation gates (for new entries only) ---
    trend_info_str = ""

    if sig in ("LONG", "SHORT") and coin not in engine.positions:
        if timeframe in SHORT_TIMEFRAMES:
            # Short TF: strength + higher TF trend
            if strength < VOL_MIN_STRENGTH:
                result["signal"] = "NEUTRAL"
                sig = "NEUTRAL"
            elif not engine.check_cooldown(coin):
                trend, details = check_higher_tf_trend(coin, timeframe)
                trend_tf = details.get("tf", "?")
                gap = details.get("gap_pct", 0)
                trend_info_str = f" {trend_tf}:{trend}({gap:.2f}%)"
                # Only block counter-trend when higher TF trend is strong
                # Weak trend (small EMA gap) or NEUTRAL → allow both directions
                is_counter_trend = (
                    (sig == "LONG" and trend == "BEARISH") or
                    (sig == "SHORT" and trend == "BULLISH")
                )
                if is_counter_trend and gap >= TREND_FILTER_MIN_GAP_PCT:
                    print(f"  {C['D']}  BLOCKED {coin} {sig}: "
                          f"{trend_tf} trend {trend} (gap={gap:.2f}%){C['R']}")
                    result["signal"] = "NEUTRAL"
                    sig = "NEUTRAL"
        else:
            # Long TF: strength + 1m RSI block
            min_str = (MIN_STRENGTH_TRENDING if regime == "TRENDING"
                       else MIN_STRENGTH_RANGING)
            if strength >= min_str and not engine.check_cooldown(coin):
                blocked, rsi_val = check_1m_rsi_block(coin, sig)
                if rsi_val is not None:
                    trend_info_str = f" 1mRSI={rsi_val:.1f}"
                if blocked:
                    print(f"  {C['D']}  BLOCKED {coin} {sig}: "
                          f"1m RSI={rsi_val:.1f}{C['R']}")
                    result["signal"] = "NEUTRAL"
                    sig = "NEUTRAL"

    # --- Late entry check (compute BEFORE signal broadcasting so data is available) ---
    late_entry_str = ""
    late_entry_data = None
    if sig in ("LONG", "SHORT") and coin not in engine.positions:
        is_late, dist_pct, late_reason = check_late_entry(df, sig)
        if is_late:
            late_entry_str = f" [LATE {dist_pct:.0f}%]"
            late_entry_data = {"distance_pct": round(dist_pct, 2), "reason": late_reason}
            notify_late_entry(coin, timeframe, sig, dist_pct, late_reason,
                              close_price=close)
            insert_alert(coin, timeframe, "late_entry", "WARNING",
                         late_reason, direction=sig, close_price=close)

    # --- Signal broadcasting (Slack + MongoDB) ---
    if tracker.has_changed(coin, timeframe, sig, strength):
        if sig in ("LONG", "SHORT"):
            notify_signal_change(coin, timeframe, result)
            insert_tracker_signal(coin, timeframe, result,
                                  late_entry=late_entry_data)
        tracker.update(coin, timeframe, sig, strength)

    # --- Portfolio heat gate (block new entries when portfolio is overexposed) ---
    if (heat_monitor is not None
            and coin not in engine.positions
            and result.get("signal") in ("LONG", "SHORT")
            and not heat_monitor.can_open()):
        print(f"  {C['D']}  HEAT LIMIT {coin}: portfolio at {heat_monitor.total_heat()*100:.1f}% risk, skipping{C['R']}")
        result["signal"] = "NEUTRAL"

    # --- Paper trading ---
    events = engine.process_scan(coin, result, latest_row, now)

    # --- Caution exit alerts (for open positions) ---
    caution_level = None
    if coin in engine.positions:
        pos = engine.positions[coin]
        caution, level, caution_reason = check_caution_exit(df, pos["direction"])
        if caution and tracker.should_send_caution(coin, timeframe, level):
            notify_caution_exit(
                coin, timeframe, pos["direction"], level, caution_reason,
                close_price=close, entry_price=pos["entry_price"],
                indicators=indicators)
            insert_alert(coin, timeframe, "caution_exit", level,
                         caution_reason, direction=pos["direction"],
                         close_price=close, entry_price=pos["entry_price"])
            tracker.mark_caution_sent(coin, timeframe, level)
            caution_level = level
            print(f"  {C['SHORT']}  {level}: {coin} {pos['direction']} — "
                  f"{caution_reason}{C['R']}")

        # --- Trailing stop notification ---
        if pos.get("trailing_active"):
            current_stop = pos["stop_loss"]
            if tracker.should_send_trailing(coin, timeframe, current_stop):
                notify_trailing_stop(
                    coin, timeframe, pos["direction"], current_stop,
                    pos["entry_price"], best_price=pos.get("best_price"))
                insert_alert(coin, timeframe, "trailing_stop", "INFO",
                             f"Trailing stop → ${current_stop:.2f}",
                             direction=pos["direction"],
                             close_price=close, entry_price=pos["entry_price"],
                             extra={"stop_price": current_stop,
                                    "best_price": pos.get("best_price")})
                tracker.mark_trailing_sent(coin, timeframe, current_stop)
                print(f"  {C['B']}  TRAILING: {coin} stop → "
                      f"${current_stop:.2f}{C['R']}")
    else:
        # Position closed or doesn't exist — clear caution/trailing state
        tracker.clear_caution(coin, timeframe)
        tracker.clear_trailing(coin, timeframe)

    # --- Console output ---
    color = C.get(sig, C["R"])
    adx = result.get("adx")
    rsi = indicators.get("rsi")
    adx_s = f" ADX={adx:.0f}" if isinstance(adx, (int, float)) else ""
    rsi_s = f" RSI={rsi:.0f}" if isinstance(rsi, (int, float)) else ""
    print(f"  {color}{C['B']}{sig:>7}{C['R']} {coin:<5} {timeframe:<4} "
          f"str={strength:<3d} {C['D']}[{regime}{adx_s}{rsi_s}]{C['R']} "
          f"{result['reason']}{trend_info_str}{late_entry_str}")

    # Squeeze indicator
    squeeze_str = ""
    if market_ctx and market_ctx.is_short_squeeze(coin):
        squeeze_str = f" {C['LONG']}[SQUEEZE]{C['R']}"

    # Market context line
    if market_ctx is not None:
        mkt_summary = market_ctx.summary_str(coin=coin)
        if mkt_summary:
            mkt_adj = result.get("market_context", {}).get("strength_adj", 0)
            adj_str = f"  mkt_adj={mkt_adj:+d}" if mkt_adj != 0 else ""
            print(f"  {C['D']}        {mkt_summary}{adj_str}{C['R']}{squeeze_str}")

    # --- Trade event notifications ---
    adx_str = f"ADX={adx:.1f}" if isinstance(adx, (int, float)) else ""
    rsi_str = f"RSI={rsi:.1f}" if isinstance(rsi, (int, float)) else ""
    atr_val = indicators.get("atr")
    atr_str = f"ATR={atr_val:.2f}" if isinstance(atr_val, (int, float)) else ""

    rsi_1m_val = None
    if "1mRSI=" in trend_info_str:
        try:
            rsi_1m_val = float(trend_info_str.split("1mRSI=")[1].strip())
        except (IndexError, ValueError):
            pass

    for ev in events:
        if isinstance(ev, dict) and ev.get("type") == "OPEN":
            pos = engine.positions.get(coin, ev)
            sid = insert_signal(coin, timeframe, result, position=pos,
                                late_entry=late_entry_data)
            if sid:
                print(f"  {C['D']}[db] signal saved {coin} {timeframe}{C['R']}")
            else:
                print(f"  {C['NEUTRAL']}[db] insert failed (check MongoDB){C['R']}")
            tp_s = f"  tp={ev['take_profit']:.2f}" if ev.get("take_profit") else ""
            ind = " | ".join(p for p in [adx_str, rsi_str, atr_str] if p)
            ind_line = f"  ({ind})" if ind else ""
            print(f"  {C['B']}>>> OPEN {coin} {ev['direction']} "
                  f"@ {ev['entry_price']:.2f}  "
                  f"size={ev['size']:.4f}  "
                  f"stop={ev['stop_loss']:.2f}{tp_s}{C['R']}{ind_line}")
            notify_trade_open(
                coin, ev["direction"], ev["entry_price"],
                ev["size"], ev["stop_loss"], ev["regime"],
                take_profit=ev.get("take_profit"),
                signal_result=result, timeframe=timeframe,
                rsi_1m=rsi_1m_val)
            # Register risk with heat monitor
            if heat_monitor is not None:
                heat_monitor.update(coin, timeframe, POSITION_SIZE_PCT)

        elif isinstance(ev, dict) and "exit_reason" in ev:
            close_signal_by_coin_tf(
                coin, timeframe,
                ev["exit_price"], ev.get("exit_reason", "MANUAL"),
                pnl=ev.get("pnl"), highest_price=ev.get("highest_price"),
            )
            pnl = ev["pnl"]
            pc = C["LONG"] if pnl >= 0 else C["SHORT"]
            ind = " | ".join(p for p in [adx_str, rsi_str, atr_str] if p)
            ind_line = f"  ({ind})" if ind else ""
            print(f"  {C['B']}<<< CLOSE {coin} {ev['direction']} "
                  f"@ {ev['exit_price']:.2f}  "
                  f"pnl={pc}{pnl:+.2f}{C['R']}  "
                  f"({ev['exit_reason']}){ind_line}")
            notify_trade_close(
                coin, ev["direction"], ev["entry_price"],
                ev["exit_price"], pnl, ev["exit_reason"],
                signal_result=result, timeframe=timeframe)
            # Remove risk from heat monitor
            if heat_monitor is not None:
                heat_monitor.remove(coin, timeframe)

    # Ensure all open positions are in DB and update prices (catches missed inserts or resumed state)
    for pos_coin, pos in engine.positions.items():
        ensure_open_trade_in_db(pos_coin, timeframe, pos)
        update_open_trade_prices(pos_coin, timeframe, pos, close,
                                 caution_level=caution_level)

    return close


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

def print_dashboard(engines, prices):
    """Print compact console dashboard across all pairs."""
    total_capital = 0
    total_unrealized = 0
    total_trades = 0

    for (coin, tf), engine in engines.items():
        # Sync open positions to dashboard DB (size, highest_price, current_price)
        for pos_coin, pos in engine.positions.items():
            cp = prices.get((coin, tf), {}).get(pos_coin, pos.get("entry_price"))
            if cp is not None:
                update_open_trade_prices(pos_coin, tf, pos, cp)
        curr = prices.get((coin, tf), {})
        unrealized = engine.get_total_unrealized_pnl(curr)
        total_capital += engine.capital
        total_unrealized += unrealized
        total_trades += len(engine.trades)

        if engine.positions:
            for c, pos in engine.positions.items():
                cp = curr.get(c, pos["entry_price"])
                pnl = engine.get_unrealized_pnl(c, cp)
                pc = C["LONG"] if pnl >= 0 else C["SHORT"]
                trail = " [trailing]" if pos.get("trailing_active") else ""
                tp_s = f"  tp={pos['take_profit']:.2f}" if pos.get("take_profit") else ""
                print(f"  [{coin} {tf}] {c} {pos['direction']} "
                      f"entry={pos['entry_price']:.2f} "
                      f"curr={cp:.2f} "
                      f"stop={pos['stop_loss']:.2f}{tp_s} "
                      f"pnl={pc}{pnl:+.2f}{C['R']}{trail}")

    equity = total_capital + total_unrealized
    pc = C["LONG"] if total_unrealized >= 0 else C["SHORT"]
    print(f"\n  Total Capital: ${total_capital:,.2f}  |  "
          f"Unrealized: {pc}{total_unrealized:+.2f}{C['R']}  |  "
          f"Equity: ${equity:,.2f}  |  "
          f"Trades: {total_trades}")


def log_trade(trade, log_dir, timeframe):
    """Append a completed trade to CSV."""
    os.makedirs(log_dir, exist_ok=True)
    csv_path = os.path.join(log_dir, f"trades_{timeframe}.csv")
    fields = ["timestamp", "coin", "direction", "regime",
              "entry_time", "entry_price", "exit_time", "exit_price",
              "size", "pnl", "exit_reason"]
    write_header = not os.path.exists(csv_path)
    with open(csv_path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        if write_header:
            writer.writeheader()
        writer.writerow({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **{k: trade[k] for k in fields if k != "timestamp"},
        })


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Unified Trading Bot — signals + paper trading")
    parser.add_argument("--capital", type=float, default=None,
                        help="Override capital per pair (default: from TRADING_PAIRS config)")
    parser.add_argument("--log-dir", default="logs",
                        help="Log directory (default: logs/)")
    parser.add_argument("--reset", action="store_true",
                        help="Ignore existing state, start fresh")
    args = parser.parse_args()

    os.makedirs(args.log_dir, exist_ok=True)
    ensure_indexes()

    # MongoDB check - must be first so it's visible in logs
    if not is_mongo_configured():
        print(f"\n  {C['NEUTRAL']}{'='*60}{C['R']}")
        print(f"  {C['NEUTRAL']}WARNING: Dashboard will be EMPTY - MongoDB not connected{C['R']}")
        print(f"  {C['NEUTRAL']}Add MONGO_URI to binance-signal-generator/.env on this server{C['R']}")
        print(f"  {C['NEUTRAL']}(Use same URI as your dashboard's .env.local){C['R']}")
        print(f"  {C['NEUTRAL']}{'='*60}{C['R']}\n")
    else:
        print(f"  {C['D']}MongoDB: connected ✓ (dashboard will show trades){C['R']}")

    # Initialize engines for each trading pair
    engines = {}
    prev_regimes = {}
    last_scan = {}
    prev_trade_counts = {}

    print(f"\n{C['B']}=== Unified Trading Bot ==={C['R']}")
    print(f"  Started: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print(f"  Pairs:   {len(TRADING_PAIRS)}")
    print()

    for (coin, tf), cfg in TRADING_PAIRS.items():
        capital = args.capital if args.capital is not None else cfg["capital"]
        state_file = os.path.join(args.log_dir,
                                  f"state_{coin}_{tf}.json")

        engine = PaperEngine(
            initial_capital=capital,
            state_file=state_file,
            coin=coin,
            timeframe=tf,
        )

        resumed = False
        if not args.reset:
            resumed = engine.load_state()

        engines[(coin, tf)] = engine
        last_scan[(coin, tf)] = 0  # force immediate first scan
        prev_trade_counts[(coin, tf)] = len(engine.trades)

        status = "RESUMED" if resumed else "NEW"
        print(f"  {C['B']}{coin} {tf}{C['R']}  "
              f"interval={cfg['scan_interval_min']}m  "
              f"capital=${engine.capital:,.2f}  "
              f"positions={len(engine.positions)}  "
              f"trades={len(engine.trades)}  [{status}]")

        # Sync resumed positions to dashboard (they weren't inserted when loaded from state)
        for pos_coin, pos in engine.positions.items():
            ensure_open_trade_in_db(pos_coin, tf, pos)

    print(f"\n  Press Ctrl+C to stop\n")

    # Signal tracker for Slack/MongoDB deduplication
    tracker = SignalTracker()

    # Portfolio heat monitor for cross-pair risk exposure
    heat_monitor = PortfolioHeatMonitor()

    shutdown = False

    def handle_sigint(sig, frame):
        nonlocal shutdown
        shutdown = True
        print(f"\n{C['D']}Shutting down...{C['R']}")

    signal.signal(signal.SIGINT, handle_sigint)
    signal.signal(signal.SIGTERM, handle_sigint)

    # Main loop: staggered scanning
    prices = {}  # (coin, tf) -> {coin: price}
    market_contexts = {}  # coin -> MarketContext
    last_market_refresh = 0  # force immediate first fetch
    last_price_refresh = 0   # 1-min price updater for open positions

    while not shutdown:
        now = time.time()
        scanned_any = False

        # --- 1-minute price refresh for all open positions ---
        if now - last_price_refresh >= 60:
            for (coin, tf), engine in engines.items():
                pos = engine.positions.get(coin)
                if pos is not None:
                    try:
                        klines = fetch_klines(coin, "1m", limit=2)
                        if klines is not None and len(klines) > 0:
                            latest_price = float(klines.iloc[-1]["close"])
                            update_open_trade_prices(coin, tf, pos, latest_price)
                            prices[(coin, tf)] = {coin: latest_price}
                    except Exception:
                        pass
            last_price_refresh = time.time()

        # Refresh market context periodically
        if now - last_market_refresh >= MARKET_REFRESH_INTERVAL:
            coins = {coin for (coin, _) in TRADING_PAIRS}
            for coin_name in coins:
                try:
                    market_contexts[coin_name] = fetch_market_context(coin_name)
                except Exception as e:
                    print(f"  {C['D']}Market context {coin_name}: {e}{C['R']}")
            last_market_refresh = time.time()
            # Print market snapshot
            for coin_name, ctx in market_contexts.items():
                summary = ctx.summary_str()
                if summary:
                    print(f"  {C['D']}[MKT {coin_name}] {summary}{C['R']}")

        for (coin, tf), cfg in TRADING_PAIRS.items():
            interval_sec = cfg["scan_interval_min"] * 60
            if now - last_scan[(coin, tf)] < interval_sec:
                continue

            # Time to scan this pair
            ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
            print(f"{C['D']}--- {coin} {tf} scan at {ts} UTC ---{C['R']}")

            engine = engines[(coin, tf)]
            mkt_ctx = market_contexts.get(coin)
            try:
                price = scan_pair(coin, tf, engine, prev_regimes, tracker,
                                  market_ctx=mkt_ctx,
                                  heat_monitor=heat_monitor)
                if price is not None:
                    prices[(coin, tf)] = {coin: price}

                # Persist state
                engine.prev_regimes = {
                    k[0]: v for k, v in prev_regimes.items()
                    if k[1] == tf
                }
                engine.save_state()

                # Snapshot equity
                if (coin, tf) in prices:
                    engine.snapshot_equity(prices[(coin, tf)],
                                          datetime.now(timezone.utc))

                # Log new trades
                for trade in engine.trades[prev_trade_counts[(coin, tf)]:]:
                    log_trade(trade, args.log_dir, tf)
                prev_trade_counts[(coin, tf)] = len(engine.trades)

            except Exception as e:
                print(f"  ERROR {coin} {tf}: {e}", file=sys.stderr)

            last_scan[(coin, tf)] = time.time()
            scanned_any = True

        if scanned_any:
            print_dashboard(engines, prices)

        # Sleep 1 second between checks
        try:
            time.sleep(1)
        except KeyboardInterrupt:
            shutdown = True
            print(f"\n{C['D']}Shutting down...{C['R']}")

    # Final save + summary
    print(f"\n{C['B']}=== Session Summary ==={C['R']}")
    for (coin, tf), engine in engines.items():
        engine.save_state()
        stats = engine.get_stats()
        pc = C["LONG"] if stats["total_pnl"] >= 0 else C["SHORT"]
        print(f"  {coin} {tf}: ${engine.capital:,.2f}  "
              f"trades={stats['total_trades']}  "
              f"WR={stats['win_rate']:.1f}%  "
              f"PnL={pc}{stats['total_pnl']:+.2f}{C['R']}")

    print("Bot stopped.")


if __name__ == "__main__":
    main()
