#!/usr/bin/env python3
"""Multi-Timeframe Trading Bot — analyzes all timeframes for signal confluence.

ONE bot per coin that:
- Fetches data from ALL timeframes (15m, 1h, 4h)
- Analyzes multi-timeframe confluence
- Executes paper trades based on aligned signals
- Tracks PnL and performance

Usage:
    python3 bot.py BTC --interval 5 --capital 10000
    python3 bot.py ETH --interval 10 --capital 5000
    python3 bot.py SOL --reset
"""

import argparse
import csv
import os
import re
import signal
import sys
import time
from datetime import datetime, timezone

from adaptive_strategy.config import KLINE_LIMIT
from adaptive_strategy.indicators import add_all_indicators
from adaptive_strategy.signals import evaluate_multi_timeframe_signal
from binance_data.data_fetcher import fetch_klines
from notifications.slack import notify_trade_open, notify_trade_close, notify_signal_change
from paper_trading.engine import PaperEngine
from db import insert_signal, close_signal_by_coin_tf, ensure_indexes, is_mongo_configured

# Valid coin symbol: 2-10 uppercase letters (BTC, ETH, SOL, etc.)
_COIN_RE = re.compile(r"^[A-Za-z]{2,10}$")

# ANSI colors for console output
COLORS = {
    "LONG": "\033[92m",   # green
    "SHORT": "\033[91m",  # red
    "NEUTRAL": "\033[93m",  # yellow
    "RESET": "\033[0m",
    "DIM": "\033[2m",
    "BOLD": "\033[1m",
}

# Timeframes to analyze (short, medium, long)
TIMEFRAMES = ["15m", "1h", "4h"]


def parse_args(argv=None):
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        description="Multi-Timeframe Trading Bot — analyzes all timeframes for signal confluence")
    parser.add_argument("coin", help="Coin symbol (e.g. BTC, ETH, SOL)")
    parser.add_argument("--interval", type=int, default=5,
                        help="Scan interval in minutes (default: 5)")
    parser.add_argument("--capital", type=float, default=10000,
                        help="Initial capital (default: 10000)")
    parser.add_argument("--state-file", default=None,
                        help="State persistence file (default: logs/state_{COIN}.json)")
    parser.add_argument("--log-dir", default="logs",
                        help="Log directory (default: logs/)")
    parser.add_argument("--reset", action="store_true",
                        help="Ignore existing state, start fresh")
    return parser.parse_args(argv)


def validate_coin(coin):
    """Validate coin symbol and return uppercased. Exits on bad input."""
    c_upper = coin.upper()
    if not _COIN_RE.match(coin):
        print(f"Error: '{coin}' is not a valid coin symbol.", file=sys.stderr)
        print("  Coins should be bare symbols like BTC, ETH, SOL", file=sys.stderr)
        sys.exit(1)
    return c_upper


def scan_and_trade(engine, coin, prev_regime):
    """Run one scan cycle: fetch multi-timeframe data, evaluate confluence, process trades.

    Returns dict with current price and regime info for tracking.
    """
    try:
        # Fetch data from all timeframes
        tf_data = {}
        for tf in TIMEFRAMES:
            df = fetch_klines(coin, tf, limit=KLINE_LIMIT)
            if df.empty:
                print(f"  {COLORS['DIM']}  {coin} {tf}: no data{COLORS['RESET']}")
                return None
            tf_data[tf] = add_all_indicators(df)

        # Multi-timeframe confluence analysis
        result = evaluate_multi_timeframe_signal(
            tf_data,
            coin=coin,
            prev_regime=prev_regime.get(coin)
        )

        # Update regime tracking
        regime = result["regime"]
        prev_regime[coin] = regime

        # Get current price from shortest timeframe (most recent)
        latest_row = tf_data["15m"].iloc[-1]
        close = result["close"]
        now = datetime.now(timezone.utc)

        sig = result["signal"]
        strength = result["strength"]
        reason = result["reason"]
        confluence = result.get("confluence", {})

        # Process trading events
        events = engine.process_scan(coin, result, latest_row, now)

        # Print signal summary with multi-timeframe info
        color = COLORS.get(sig, COLORS["RESET"])
        adx = result.get("adx")
        indicators = result.get("indicators", {})
        rsi = indicators.get("rsi") if indicators else None

        adx_brief = f" ADX={adx:.0f}" if isinstance(adx, (int, float)) else ""
        rsi_brief = f" RSI={rsi:.0f}" if isinstance(rsi, (int, float)) else ""

        # Show timeframe alignment
        tf_status = " | ".join([
            f"{tf}:{confluence.get(tf, '?')}"
            for tf in TIMEFRAMES
        ])

        print(f"  {color}{COLORS['BOLD']}{sig:>7}{COLORS['RESET']} "
              f"{coin:<5} "
              f"str={strength:<3d} "
              f"{COLORS['DIM']}[{regime}{adx_brief}{rsi_brief}]{COLORS['RESET']}")
        print(f"         {COLORS['DIM']}TF: {tf_status}{COLORS['RESET']}")
        print(f"         {COLORS['DIM']}{reason}{COLORS['RESET']}")

        # Format indicator details for trade events
        rsi_val = indicators.get("rsi")
        atr_val = indicators.get("atr")
        adx_str = f"ADX={adx:.1f}" if isinstance(adx, (int, float)) else ""
        rsi_str = f"RSI={rsi_val:.1f}" if isinstance(rsi_val, (int, float)) else ""
        atr_str = f"ATR={atr_val:.2f}" if isinstance(atr_val, (int, float)) else ""

        # Handle trade events
        for ev in events:
            if isinstance(ev, dict) and "type" in ev and ev["type"] == "OPEN":
                insert_signal(coin, "MULTI", result)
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

                print(f"  {COLORS['BOLD']}>>> OPEN {coin} {ev['direction']} "
                      f"@ {ev['entry_price']:.2f}  "
                      f"size={ev['size']:.4f}  "
                      f"stop={ev['stop_loss']:.2f}"
                      f"{tp_str}{COLORS['RESET']}"
                      f"{ind_line}"
                      f"{strat_detail}")

                notify_trade_open(
                    coin, ev["direction"], ev["entry_price"],
                    ev["size"], ev["stop_loss"], ev["regime"],
                    take_profit=ev.get("take_profit"),
                    signal_result=result, timeframe="MULTI")

                notify_signal_change(coin, "MULTI", result)

            elif isinstance(ev, dict) and "exit_reason" in ev:
                close_signal_by_coin_tf(
                    coin, "MULTI",
                    ev["exit_price"], ev.get("exit_reason", "MANUAL"),
                )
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
                    signal_result=result, timeframe="MULTI")

        return {"price": close, "regime": regime}

    except Exception as e:
        print(f"  ERROR {coin}: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return None


def print_dashboard(engine, coin, price_info, cycle):
    """Print compact console dashboard with current state."""
    if price_info is None:
        return

    price = price_info.get("price", 0)
    prices = {coin: price}

    unrealized = engine.get_total_unrealized_pnl(prices)
    equity = engine.capital + unrealized
    stats = engine.get_stats()

    # Capital line
    print(f"\n  Capital: ${engine.capital:,.2f}  |  "
          f"Unrealized: {_pnl_str(unrealized)}  |  "
          f"Equity: ${equity:,.2f}")

    # Open positions
    if engine.positions:
        for c, pos in engine.positions.items():
            curr_price = prices.get(c, pos["entry_price"])
            pnl = engine.get_unrealized_pnl(c, curr_price)
            pnl_str = _pnl_str(pnl)
            trail = " [trailing]" if pos.get("trailing_active") else ""
            tp_str = f"  tp={pos['take_profit']:.2f}" if pos.get("take_profit") else ""
            print(f"  Open: {c} {pos['direction']} "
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


def print_banner(coin, interval, capital, state_file, resumed):
    """Print startup configuration banner."""
    status = "Resumed" if resumed else "New session"
    print(f"\n{COLORS['BOLD']}=== Multi-Timeframe Trading Bot ==={COLORS['RESET']}")
    if not is_mongo_configured():
        print(f"  {COLORS['NEUTRAL']}WARNING: MONGO_URI not set. Dashboard will be empty.{COLORS['RESET']}")
    print(f"  Coin:       {coin}")
    print(f"  Timeframes: {', '.join(TIMEFRAMES)} (multi-TF confluence)")
    print(f"  Interval:   {interval}m")
    print(f"  Capital:    ${capital:,.2f}")
    print(f"  State:      {state_file}")
    print(f"  Status:     {status}")
    print(f"  Started:    {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print(f"  Press Ctrl+C to stop\n")


def main(argv=None):
    args = parse_args(argv)
    coin = validate_coin(args.coin)

    # Default state file based on coin
    state_file = args.state_file or os.path.join(args.log_dir, f"state_{coin}.json")

    engine = PaperEngine(
        initial_capital=args.capital,
        state_file=state_file,
    )
    engine.timeframe = "MULTI"  # Multi-timeframe mode

    # Load or reset state
    resumed = False
    if not args.reset and engine.load_state():
        resumed = True
    else:
        engine.save_state()

    ensure_indexes()

    # Regime tracking per coin
    prev_regime = dict(engine.prev_regimes) if hasattr(engine, 'prev_regimes') else {}

    print_banner(coin, args.interval, engine.capital, state_file, resumed)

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
            price_info = scan_and_trade(engine, coin, prev_regime)

            # Persist regime tracking
            if not hasattr(engine, 'prev_regimes'):
                engine.prev_regimes = {}
            engine.prev_regimes = dict(prev_regime)
            engine.save_state()

            # Log any new trades
            for trade in engine.trades[prev_trade_count:]:
                log_trade(trade, args.log_dir)
            prev_trade_count = len(engine.trades)

            # Snapshot equity and save
            if price_info:
                prices = {coin: price_info["price"]}
                engine.snapshot_equity(prices, datetime.now(timezone.utc))
                engine.save_state()

            print_dashboard(engine, coin, price_info, cycle)

        except Exception as e:
            print(f"  ERROR in scan cycle: {e}", file=sys.stderr)
            import traceback
            traceback.print_exc()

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
    if not hasattr(engine, 'prev_regimes'):
        engine.prev_regimes = {}
    engine.prev_regimes = dict(prev_regime)
    engine.save_state()

    stats = engine.get_stats()
    print(f"\n{COLORS['BOLD']}=== Session Summary ==={COLORS['RESET']}")
    print(f"  Coin:     {coin}")
    print(f"  Capital:  ${engine.capital:,.2f}")
    print(f"  Trades:   {stats['total_trades']}")
    print(f"  Win Rate: {stats['win_rate']:.1f}%")
    print(f"  Total PnL: {_pnl_str(stats['total_pnl'])}")
    print("Bot stopped.")


if __name__ == "__main__":
    main()
