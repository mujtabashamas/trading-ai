#!/usr/bin/env python3
"""Paper Trading Bot — runs live, executes simulated trades, tracks PnL.

Usage:
    python3 paper_trader.py flx:GOLD flx:SILVER --timeframe 1h --interval 5
    python3 paper_trader.py flx:GOLD --timeframe 4h --capital 5000
    python3 paper_trader.py flx:SILVER --timeframe 1h --reset
"""

import argparse
import csv
import os
import signal
import sys
import time
from datetime import datetime, timezone

from adaptive_strategy.config import (
    KLINE_LIMIT,
    RSI_1M_BLOCK_OVERBOUGHT, RSI_1M_BLOCK_OVERSOLD, RSI_1M_KLINE_LIMIT,
    MIN_STRENGTH_TRENDING, MIN_STRENGTH_RANGING,
    SHORT_TIMEFRAMES, VOL_MIN_STRENGTH,
)
from adaptive_strategy.indicators import add_all_indicators, add_rsi
from adaptive_strategy.signals import evaluate_signals, check_higher_tf_trend
from bot import validate_coins, COLORS, DEFAULT_COINS
from hl_data.data_fetcher import fetch_klines
from notifications.slack import notify_trade_open, notify_trade_close
from paper_trading.engine import PaperEngine


def parse_args(argv=None):
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        description="Paper Trading Bot — simulated live trading with adaptive strategy")
    parser.add_argument("coins", nargs="*", default=DEFAULT_COINS,
                        help="Coin symbols (default: flx:GOLD flx:SILVER)")
    parser.add_argument("--timeframe", default="1h",
                        choices=["1m", "5m", "15m", "30m", "1h", "4h", "1d"],
                        help="Single timeframe to trade (default: 1h)")
    parser.add_argument("--interval", type=int, default=5,
                        help="Scan interval in minutes (default: 5)")
    parser.add_argument("--capital", type=float, default=10000,
                        help="Initial capital (default: 10000)")
    parser.add_argument("--state-file", default="paper_state.json",
                        help="State persistence file (default: paper_state.json)")
    parser.add_argument("--log-dir", default="logs",
                        help="Trade log directory (default: logs/)")
    parser.add_argument("--reset", action="store_true",
                        help="Ignore existing state, start fresh")
    return parser.parse_args(argv)


def check_1m_rsi_block(coin, signal_dir):
    """Fetch 1m klines and check if RSI contradicts the signal direction.

    Returns (blocked: bool, rsi_value: float or None).
    On any failure, returns (False, None) — allow trade through.
    """
    try:
        df_1m = fetch_klines(coin, "1m", limit=RSI_1M_KLINE_LIMIT)
        if df_1m.empty or len(df_1m) < 15:
            return False, None
        df_1m = add_rsi(df_1m)
        rsi_1m = df_1m["rsi"].iloc[-1]
        if rsi_1m != rsi_1m:  # NaN check
            return False, None
        if signal_dir == "LONG" and rsi_1m > RSI_1M_BLOCK_OVERBOUGHT:
            return True, rsi_1m
        if signal_dir == "SHORT" and rsi_1m < RSI_1M_BLOCK_OVERSOLD:
            return True, rsi_1m
        return False, rsi_1m
    except Exception:
        return False, None


def scan_and_trade(engine, coins, timeframe, prev_regimes):
    """Run one scan cycle: fetch data, evaluate signals, process trades.

    Returns {coin: current_close} for equity tracking.
    """
    # Lazy import db module
    try:
        import db as _db
    except Exception:
        _db = None

    prices = {}
    for coin in coins:
        try:
            df = fetch_klines(coin, timeframe, limit=KLINE_LIMIT)
            if df.empty:
                print(f"  {COLORS['DIM']}  {coin}: no data{COLORS['RESET']}")
                continue

            df = add_all_indicators(df)

            # Pass prev_regime for hysteresis
            prev_regime = prev_regimes.get(coin, None)
            result = evaluate_signals(df, prev_regime=prev_regime, timeframe=timeframe)

            # Update prev_regimes for next scan
            prev_regimes[coin] = result["regime"]

            latest_row = df.iloc[-1]
            close = result["close"]
            prices[coin] = close
            now = datetime.now(timezone.utc)

            sig = result["signal"]
            strength = result["strength"]
            regime = result["regime"]
            reason = result["reason"]

            # Confirmation gates (only for new entries)
            trend_info_str = ""
            if sig in ("LONG", "SHORT") and coin not in engine.positions:
                if timeframe in SHORT_TIMEFRAMES:
                    # Short TF: check strength and higher TF trend
                    if strength < VOL_MIN_STRENGTH:
                        result["signal"] = "NEUTRAL"
                        sig = "NEUTRAL"
                    elif not engine.check_cooldown(coin):
                        trend, trend_details = check_higher_tf_trend(
                            coin, timeframe)
                        trend_tf = trend_details.get("tf", "?")
                        gap = trend_details.get("gap_pct", 0)
                        trend_info_str = f" {trend_tf}:{trend}({gap:.2f}%)"

                        blocked = False
                        if trend == "NEUTRAL":
                            blocked = True
                        elif sig == "LONG" and trend == "BEARISH":
                            blocked = True
                        elif sig == "SHORT" and trend == "BULLISH":
                            blocked = True

                        if blocked:
                            print(f"  {COLORS['DIM']}  BLOCKED {coin} {sig}: "
                                  f"{trend_tf} trend {trend} contradicts"
                                  f"{COLORS['RESET']}")
                            result["signal"] = "NEUTRAL"
                            sig = "NEUTRAL"
                else:
                    # Long TF: check strength + 1m RSI block
                    min_str = (MIN_STRENGTH_TRENDING if regime == "TRENDING"
                               else MIN_STRENGTH_RANGING)
                    if strength >= min_str and not engine.check_cooldown(coin):
                        blocked, rsi_val = check_1m_rsi_block(coin, sig)
                        if rsi_val is not None:
                            trend_info_str = f" 1mRSI={rsi_val:.1f}"
                        if blocked:
                            print(f"  {COLORS['DIM']}  BLOCKED {coin} {sig}: "
                                  f"1m RSI={rsi_val:.1f} contradicts direction"
                                  f"{COLORS['RESET']}")
                            result["signal"] = "NEUTRAL"
                            sig = "NEUTRAL"

            events = engine.process_scan(coin, result, latest_row, now)

            # Build indicator summary for console logs
            indicators = result.get("indicators", {})

            # Print signal line with indicator summary
            color = COLORS.get(sig, COLORS["RESET"])
            _adx = result.get("adx")
            _rsi = indicators.get("rsi") if indicators else None
            adx_brief = f" ADX={_adx:.0f}" if isinstance(_adx, (int, float)) else ""
            rsi_brief = f" RSI={_rsi:.0f}" if isinstance(_rsi, (int, float)) else ""
            print(f"  {color}{COLORS['BOLD']}{sig:>7}{COLORS['RESET']} "
                  f"{coin:<5} {timeframe:<4} "
                  f"str={strength:<3d} "
                  f"{COLORS['DIM']}[{regime}{adx_brief}{rsi_brief}]{COLORS['RESET']} "
                  f"{reason}{trend_info_str}")
            adx = result.get("adx")
            rsi_val = indicators.get("rsi")
            atr_val = indicators.get("atr")
            adx_str = f"ADX={adx:.1f}" if isinstance(adx, (int, float)) else ""
            rsi_str = f"RSI={rsi_val:.1f}" if isinstance(rsi_val, (int, float)) else ""
            atr_str = f"ATR={atr_val:.2f}" if isinstance(atr_val, (int, float)) else ""

            # Extract rsi_1m value for Slack (backward compat)
            rsi_1m_val = None
            if trend_info_str and "1mRSI=" in trend_info_str:
                try:
                    rsi_1m_val = float(trend_info_str.split("1mRSI=")[1].strip())
                except (IndexError, ValueError):
                    pass

            # Print trade events + Slack notifications + MongoDB
            for ev in events:
                if isinstance(ev, dict) and "type" in ev and ev["type"] == "OPEN":
                    tp_str = f"  tp={ev['take_profit']:.2f}" if ev.get('take_profit') else ""
                    ind_parts = [p for p in [adx_str, rsi_str, atr_str] if p]
                    ind_line = f"  ({' | '.join(ind_parts)})" if ind_parts else ""
                    # Regime-specific detail
                    strat_detail = ""
                    if regime == "TRENDING":
                        e8 = indicators.get("ema_8")
                        e21 = indicators.get("ema_21")
                        e55 = indicators.get("ema_55")
                        if all(isinstance(v, (int, float)) for v in [e8, e21, e55]):
                            cross = ">" if e8 > e21 else "<"
                            strat_detail = (f"\n           EMA8({e8:.2f}){cross}"
                                            f"EMA21({e21:.2f}) EMA55={e55:.2f}")
                    else:
                        bb_u = indicators.get("bb_upper")
                        bb_l = indicators.get("bb_lower")
                        if all(isinstance(v, (int, float)) for v in [bb_u, bb_l]):
                            strat_detail = f"\n           BB={bb_l:.2f}-{bb_u:.2f}"
                    rsi_1m_part = f"  1mRSI={rsi_1m_val:.1f}" if rsi_1m_val else ""
                    print(f"  {COLORS['BOLD']}>>> OPEN {coin} {ev['direction']} "
                          f"@ {ev['entry_price']:.2f}  "
                          f"size={ev['size']:.4f}  "
                          f"stop={ev['stop_loss']:.2f}"
                          f"{tp_str}{COLORS['RESET']}"
                          f"{ind_line}{rsi_1m_part}"
                          f"{strat_detail}")
                    notify_trade_open(
                        coin, ev["direction"], ev["entry_price"],
                        ev["size"], ev["stop_loss"], ev["regime"],
                        take_profit=ev.get("take_profit"),
                        signal_result=result, timeframe=timeframe,
                        rsi_1m=rsi_1m_val)
                    # MongoDB: insert trade signal
                    if _db:
                        try:
                            pos = engine.positions.get(coin, {})
                            _db.insert_signal(coin, timeframe, result,
                                              size=ev.get("size"), position=pos)
                        except Exception:
                            pass
                elif isinstance(ev, dict) and "exit_reason" in ev:
                    pnl = ev["pnl"]
                    pnl_color = COLORS["LONG"] if pnl >= 0 else COLORS["SHORT"]
                    ind_parts = [p for p in [adx_str, rsi_str, atr_str] if p]
                    ind_line = f"  ({' | '.join(ind_parts)})" if ind_parts else ""
                    print(f"  {COLORS['BOLD']}<<< CLOSE {coin} {ev['direction']} "
                          f"@ {ev['exit_price']:.2f}  "
                          f"pnl={pnl_color}{pnl:+.2f}{COLORS['RESET']}  "
                          f"({ev['exit_reason']})"
                          f"{ind_line}")
                    notify_trade_close(
                        coin, ev["direction"], ev["entry_price"],
                        ev["exit_price"], pnl, ev["exit_reason"],
                        signal_result=result, timeframe=timeframe)
                    # MongoDB: close trade signal
                    if _db:
                        try:
                            _db.close_signal_by_coin_tf(
                                coin, timeframe, ev["exit_price"],
                                exit_reason=ev["exit_reason"],
                                pnl=pnl,
                                highest_price=ev.get("best_price"))
                        except Exception:
                            pass

            # MongoDB: update open trade prices
            if _db and coin in engine.positions:
                try:
                    _db.update_open_trade_prices(
                        coin, timeframe, engine.positions[coin], close)
                except Exception:
                    pass

        except Exception as e:
            print(f"  ERROR {coin}: {e}", file=sys.stderr)

    return prices


def print_dashboard(engine, prices, cycle, timeframe):
    """Print compact console dashboard with current state."""
    unrealized = engine.get_total_unrealized_pnl(prices)
    equity = engine.capital + unrealized
    stats = engine.get_stats()

    # Capital line
    print(f"\n  Capital: ${engine.capital:,.2f}  |  "
          f"Unrealized: {_pnl_str(unrealized)}  |  "
          f"Equity: ${equity:,.2f}")

    # Open positions
    if engine.positions:
        for coin, pos in engine.positions.items():
            curr_price = prices.get(coin, pos["entry_price"])
            pnl = engine.get_unrealized_pnl(coin, curr_price)
            pnl_str = _pnl_str(pnl)
            trail = " [trailing]" if pos.get("trailing_active") else ""
            tp_str = f"  tp={pos['take_profit']:.2f}" if pos.get("take_profit") else ""
            print(f"  Open: {coin} {pos['direction']} "
                  f"entry={pos['entry_price']:.2f} "
                  f"current={curr_price:.2f} "
                  f"stop={pos['stop_loss']:.2f}"
                  f"{tp_str} "
                  f"pnl={pnl_str}{trail}")

    # Cooldown info
    if engine.cooldown_remaining:
        cd_parts = [f"{c}:{n}" for c, n in engine.cooldown_remaining.items()]
        print(f"  Cooldowns: {', '.join(cd_parts)}")

    # Session stats
    total = stats["total_trades"]
    wr = stats["win_rate"]
    total_pnl = stats["total_pnl"]
    print(f"  Session: {total} trades | Win Rate: {wr:.1f}% | "
          f"Total PnL: {_pnl_str(total_pnl)}")


def _pnl_str(pnl):
    """Format PnL with color."""
    color = COLORS["LONG"] if pnl >= 0 else COLORS["SHORT"]
    return f"{color}{pnl:+.2f}{COLORS['RESET']}"


def log_trade(trade, log_dir):
    """Append a completed trade to the CSV trade log."""
    os.makedirs(log_dir, exist_ok=True)
    csv_path = os.path.join(log_dir, "paper_trades.csv")

    fields = [
        "timestamp", "coin", "direction", "regime",
        "entry_time", "entry_price", "exit_time", "exit_price",
        "size", "pnl", "exit_reason",
    ]
    write_header = not os.path.exists(csv_path)

    with open(csv_path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        if write_header:
            writer.writeheader()
        writer.writerow({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "coin": trade["coin"],
            "direction": trade["direction"],
            "regime": trade["regime"],
            "entry_time": trade["entry_time"],
            "entry_price": trade["entry_price"],
            "exit_time": trade["exit_time"],
            "exit_price": trade["exit_price"],
            "size": trade["size"],
            "pnl": trade["pnl"],
            "exit_reason": trade["exit_reason"],
        })


def print_banner(coins, timeframe, interval, capital, state_file, resumed):
    """Print startup configuration banner."""
    status = "Resumed" if resumed else "New session"
    print(f"\n{COLORS['BOLD']}=== Paper Trader (Hyperliquid) ==={COLORS['RESET']}")
    print(f"  Coins:     {', '.join(coins)}")
    print(f"  Timeframe: {timeframe}")
    print(f"  Interval:  {interval}m")
    print(f"  Capital:   ${capital:,.2f}")
    print(f"  State:     {state_file}")
    print(f"  Status:    {status}")
    print(f"  Started:   {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print(f"  Press Ctrl+C to stop\n")


def main(argv=None):
    args = parse_args(argv)
    coins = validate_coins(args.coins)

    # Initialize MongoDB indexes
    try:
        import db as _db
        _db.ensure_indexes()
        if _db.is_mongo_configured():
            print(f"  {COLORS['DIM']}MongoDB: connected ({_db.MONGO_DB_NAME}){COLORS['RESET']}")
        else:
            print(f"  {COLORS['DIM']}MongoDB: not configured (trades won't be stored){COLORS['RESET']}")
    except Exception as e:
        print(f"  {COLORS['DIM']}MongoDB: init failed ({e}){COLORS['RESET']}")

    engine = PaperEngine(
        initial_capital=args.capital,
        state_file=args.state_file,
    )
    engine.timeframe = args.timeframe

    # Load or reset state
    resumed = False
    if not args.reset and engine.load_state():
        resumed = True
        # Sync any open positions to MongoDB
        try:
            import db as _db
            for coin, pos in engine.positions.items():
                _db.ensure_open_trade_in_db(coin, args.timeframe, pos)
        except Exception:
            pass
    else:
        engine.save_state()

    # prev_regimes: restore from engine state (persisted in v2)
    prev_regimes = dict(engine.prev_regimes)

    print_banner(coins, args.timeframe, args.interval,
                 engine.capital, args.state_file, resumed)

    shutdown = False

    def handle_sigint(sig, frame):
        nonlocal shutdown
        shutdown = True
        print(f"\n{COLORS['DIM']}Shutting down...{COLORS['RESET']}")

    signal.signal(signal.SIGINT, handle_sigint)

    cycle = 0
    prev_trade_count = len(engine.trades)

    while not shutdown:
        cycle += 1
        ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
        print(f"\n{COLORS['DIM']}--- scan #{cycle} at {ts} UTC ---{COLORS['RESET']}")

        try:
            prices = scan_and_trade(engine, coins, args.timeframe, prev_regimes)

            # Persist prev_regimes to engine for state saving
            engine.prev_regimes = dict(prev_regimes)
            engine.save_state()

            # Log any new trades
            for trade in engine.trades[prev_trade_count:]:
                log_trade(trade, args.log_dir)
            prev_trade_count = len(engine.trades)

            # Snapshot equity and save
            if prices:
                engine.snapshot_equity(prices, datetime.now(timezone.utc))
                engine.save_state()

            print_dashboard(engine, prices, cycle, args.timeframe)

        except Exception as e:
            print(f"  ERROR in scan cycle: {e}", file=sys.stderr)

        # Sleep in 1-second increments for responsive shutdown
        if not shutdown:
            for _ in range(args.interval * 60):
                if shutdown:
                    break
                try:
                    time.sleep(1)
                except KeyboardInterrupt:
                    shutdown = True
                    print(f"\n{COLORS['DIM']}Shutting down...{COLORS['RESET']}")

    # Final save
    engine.prev_regimes = dict(prev_regimes)
    engine.save_state()
    stats = engine.get_stats()
    print(f"\n{COLORS['BOLD']}=== Session Summary ==={COLORS['RESET']}")
    print(f"  Capital:  ${engine.capital:,.2f}")
    print(f"  Trades:   {stats['total_trades']}")
    print(f"  Win Rate: {stats['win_rate']:.1f}%")
    print(f"  Total PnL: {_pnl_str(stats['total_pnl'])}")
    print("Paper trader stopped.")


if __name__ == "__main__":
    main()
