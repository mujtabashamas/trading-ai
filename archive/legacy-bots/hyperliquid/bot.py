#!/usr/bin/env python3
"""24/7 Signal Bot — continuously scans coins and logs signal changes."""

import argparse
import logging
import os
import re
import signal
import sys
import time
from datetime import datetime, timezone

from adaptive_strategy.config import TIMEFRAMES, KLINE_LIMIT, SHORT_TIMEFRAMES
from adaptive_strategy.indicators import add_all_indicators
from adaptive_strategy.signals import evaluate_signals, check_higher_tf_trend
from hl_data.data_fetcher import fetch_klines
from notifications.slack import notify_signal_change

# Valid coin symbol: letters or flx: prefix (flx:GOLD, flx:SILVER, BTC, etc.)
_COIN_RE = re.compile(r"^(?:flx:)?[A-Za-z]{2,10}$")

# Default coins for Hyperliquid metals trading
DEFAULT_COINS = ["flx:GOLD", "flx:SILVER"]

# ANSI colors for console output
COLORS = {
    "LONG": "\033[92m",   # green
    "SHORT": "\033[91m",  # red
    "NEUTRAL": "\033[93m",  # yellow
    "RESET": "\033[0m",
    "DIM": "\033[2m",
    "BOLD": "\033[1m",
}


def parse_args(argv=None):
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        description="24/7 Signal Bot — continuously scans and logs signals")
    parser.add_argument("coins", nargs="*", default=DEFAULT_COINS,
                        help="Coin symbols (default: flx:GOLD flx:SILVER)")
    parser.add_argument("--interval", type=int, default=1,
                        help="Scan interval in minutes (default: 1)")
    parser.add_argument("--timeframes", nargs="+", default=TIMEFRAMES,
                        choices=TIMEFRAMES, metavar="TF",
                        help=f"Timeframes to monitor (default: all {len(TIMEFRAMES)})")
    parser.add_argument("--log-dir", default="logs",
                        help="Log directory (default: logs/)")
    return parser.parse_args(argv)


class SignalTracker:
    """Tracks last signal per (coin, timeframe) to detect meaningful changes."""

    def __init__(self, strength_threshold=10):
        self._last = {}  # (coin, tf) -> {"signal": str, "strength": int}
        self.strength_threshold = strength_threshold

    def has_changed(self, coin, tf, signal, strength):
        """Return True if signal changed direction or strength shifted significantly."""
        key = (coin, tf)
        prev = self._last.get(key)

        if prev is None:
            return True

        if signal != prev["signal"]:
            return True

        if abs(strength - prev["strength"]) >= self.strength_threshold:
            return True

        return False

    def update(self, coin, tf, signal, strength):
        """Record the latest signal."""
        self._last[(coin, tf)] = {"signal": signal, "strength": strength}

    def get_last(self, coin, tf):
        """Get last recorded signal for a (coin, tf) pair."""
        return self._last.get((coin, tf))


def format_console_line(coin, tf, result):
    """Format a colorized multi-line console summary with indicators."""
    sig = result["signal"]
    color = COLORS.get(sig, COLORS["RESET"])
    strength = result["strength"]
    regime = result["regime"]
    reason = result["reason"]
    close = result.get("close")
    indicators = result.get("indicators", {})

    close_str = f"${close:,.2f}" if isinstance(close, (int, float)) else ""
    adx = result.get("adx")
    adx_str = f"ADX:{adx:.1f}" if isinstance(adx, (int, float)) else ""

    rsi = indicators.get("rsi")
    rsi_str = f"RSI:{rsi:.1f}" if isinstance(rsi, (int, float)) else ""

    # SL / TP
    stop = result.get("stop_loss")
    tp = result.get("take_profit")
    sl_str = ""
    tp_str = ""
    if isinstance(close, (int, float)) and close > 0:
        if isinstance(stop, (int, float)):
            sl_pct = abs(stop - close) / close * 100
            sl_str = f"SL:${stop:,.2f}({sl_pct:.1f}%)"
        if isinstance(tp, (int, float)):
            tp_pct = abs(tp - close) / close * 100
            tp_str = f"TP:${tp:,.2f}({tp_pct:.1f}%)"

    # BB info
    bb_str = ""
    bb_upper = indicators.get("bb_upper")
    bb_lower = indicators.get("bb_lower")
    if all(isinstance(v, (int, float)) for v in [bb_upper, bb_lower]):
        bb_str = f"BB:{bb_lower:.2f}-{bb_upper:.2f}"

    line1 = (
        f"{color}{COLORS['BOLD']}{sig:>7}{COLORS['RESET']} "
        f"{coin:<5} {tf:<4} "
        f"str={strength:<3d} "
        f"{COLORS['DIM']}[{regime}]{COLORS['RESET']} "
        f"{close_str} {adx_str} {rsi_str} {bb_str}"
    )
    parts = [line1]

    if sl_str or tp_str:
        targets = " | ".join(p for p in [tp_str, sl_str] if p)
        parts.append(f"         {COLORS['DIM']}{targets}{COLORS['RESET']}")

    parts.append(f"         {COLORS['DIM']}{reason}{COLORS['RESET']}")

    return "\n".join(parts)


def format_log_entry(coin, tf, result):
    """Format a structured log entry for file logging."""
    parts = [
        f"coin={coin}",
        f"tf={tf}",
        f"signal={result['signal']}",
        f"strength={result['strength']}",
        f"regime={result['regime']}",
        f"adx={result.get('adx', 'N/A')}",
        f"close={result.get('close', 'N/A')}",
        f"stop_loss={result.get('stop_loss', 'N/A')}",
        f"take_profit={result.get('take_profit', 'N/A')}",
        f"reason={result['reason']}",
    ]
    indicators = result.get("indicators", {})
    for k, v in indicators.items():
        if v is not None:
            parts.append(f"{k}={v}")
    return " | ".join(parts)


def setup_file_logger(coin, log_dir):
    """Create a file logger for a specific coin, rotating daily."""
    os.makedirs(log_dir, exist_ok=True)
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    log_file = os.path.join(log_dir, f"{coin}_{date_str}.log")

    logger = logging.getLogger(f"bot.{coin}")
    logger.setLevel(logging.INFO)

    # Avoid duplicate handlers on repeated calls
    logger.handlers = [
        h for h in logger.handlers
        if isinstance(h, logging.FileHandler) and h.baseFilename == os.path.abspath(log_file)
    ]

    if not any(
        isinstance(h, logging.FileHandler) and h.baseFilename == os.path.abspath(log_file)
        for h in logger.handlers
    ):
        fh = logging.FileHandler(log_file)
        fh.setLevel(logging.INFO)
        fh.setFormatter(logging.Formatter("%(asctime)s %(message)s",
                                          datefmt="%Y-%m-%d %H:%M:%S"))
        logger.addHandler(fh)

    return logger


def scan_coin(coin, timeframes, tracker, file_loggers, log_dir):
    """Run one scan cycle for a single coin across all timeframes.

    Returns list of (coin, tf, result) tuples that were logged (signal changed).
    """
    logged = []

    for tf in timeframes:
        try:
            df = fetch_klines(coin, tf, limit=KLINE_LIMIT)
            df = add_all_indicators(df)
            result = evaluate_signals(df, timeframe=tf)

            sig = result["signal"]
            strength = result["strength"]

            # Market context adjustment (funding rate, F&G)
            try:
                from market_data.context import fetch_market_context
                mctx = fetch_market_context(coin)
                adj = mctx.strength_adjustment(sig)
                if adj != 0:
                    result["strength"] = max(0, min(100, strength + adj))
                    result["reason"] += f" [mkt:{mctx.summary_str()}]"
            except Exception:
                pass  # Market context is optional

            # Higher TF trend filter for short TF volatility window signals
            if sig in ("LONG", "SHORT") and tf in SHORT_TIMEFRAMES:
                trend, trend_info = check_higher_tf_trend(coin, tf)
                trend_tf = trend_info.get("tf", "?")
                if (sig == "LONG" and trend == "BEARISH") or \
                   (sig == "SHORT" and trend == "BULLISH"):
                    result["reason"] += f" [BLOCKED by {trend_tf} trend: {trend}]"
                    result["signal"] = "NEUTRAL"
                    sig = "NEUTRAL"
                elif trend == "NEUTRAL":
                    result["reason"] += f" [BLOCKED: {trend_tf} trend NEUTRAL]"
                    result["signal"] = "NEUTRAL"
                    sig = "NEUTRAL"

            # Economic calendar gate for metals (macro events invalidate technicals)
            if sig in ("LONG", "SHORT") and ("GOLD" in coin.upper() or "SILVER" in coin.upper()):
                try:
                    from market_data.economic_calendar import should_skip_entry
                    skip, skip_reason = should_skip_entry(hours_window=4)
                    if skip:
                        result["reason"] += f" [SKIPPED: {skip_reason}]"
                        sig = result["signal"] = "NEUTRAL"
                except Exception:
                    pass

            # DXY filter for GOLD/SILVER
            if sig in ("LONG", "SHORT"):
                try:
                    from market_data.dxy import dxy_signal_adjustment
                    sig, dxy_suffix = dxy_signal_adjustment(coin, sig)
                    result["signal"] = sig
                    if dxy_suffix:
                        result["reason"] += dxy_suffix
                except Exception:
                    pass

            if tracker.has_changed(coin, tf, sig, strength):
                # Log to console
                print(format_console_line(coin, tf, result))

                # Log to file
                if coin not in file_loggers:
                    file_loggers[coin] = setup_file_logger(coin, log_dir)
                file_loggers[coin].info(format_log_entry(coin, tf, result))

                # Slack notification (only for LONG/SHORT, not NEUTRAL)
                if sig in ("LONG", "SHORT"):
                    notify_signal_change(coin, tf, result)
                    # MongoDB: insert tracker signal
                    try:
                        import db as _db
                        _db.insert_tracker_signal(coin, tf, result)
                    except Exception:
                        pass

                tracker.update(coin, tf, sig, strength)
                logged.append((coin, tf, result))

        except Exception as e:
            print(f"  ERROR {coin} {tf}: {e}", file=sys.stderr)

    return logged


def print_banner(coins, timeframes, interval, log_dir):
    """Print startup configuration banner."""
    print(f"\n{COLORS['BOLD']}=== Signal Bot (Hyperliquid) ==={COLORS['RESET']}")
    print(f"  Coins:      {', '.join(coins)}")
    print(f"  Timeframes: {', '.join(timeframes)}")
    print(f"  Interval:   {interval}m")
    print(f"  Log dir:    {log_dir}/")
    print(f"  Started:    {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print(f"  Press Ctrl+C to stop\n")


def validate_coins(raw_coins):
    """Validate coin symbols. Exits on bad input."""
    coins = []
    for c in raw_coins:
        if not _COIN_RE.match(c):
            print(f"Error: '{c}' is not a valid coin symbol.", file=sys.stderr)
            print("  Coins should be like flx:GOLD, flx:SILVER, BTC", file=sys.stderr)
            sys.exit(1)
        # Preserve flx: prefix as-is, uppercase the rest
        if c.startswith("flx:"):
            coins.append("flx:" + c[4:].upper())
        else:
            coins.append(c.upper())
    return coins


def main(argv=None):
    args = parse_args(argv)
    coins = validate_coins(args.coins)
    timeframes = args.timeframes
    interval = args.interval
    log_dir = args.log_dir

    # Initialize MongoDB indexes
    try:
        import db as _db
        _db.ensure_indexes()
        if _db.is_mongo_configured():
            print(f"  {COLORS['DIM']}MongoDB: connected ({_db.MONGO_DB_NAME}){COLORS['RESET']}")
        else:
            print(f"  {COLORS['DIM']}MongoDB: not configured (signals won't be stored){COLORS['RESET']}")
    except Exception as e:
        print(f"  {COLORS['DIM']}MongoDB: init failed ({e}){COLORS['RESET']}")

    print_banner(coins, timeframes, interval, log_dir)

    tracker = SignalTracker()
    file_loggers = {}
    shutdown = False

    def handle_sigint(sig, frame):
        nonlocal shutdown
        shutdown = True
        print(f"\n{COLORS['DIM']}Shutting down...{COLORS['RESET']}")

    signal.signal(signal.SIGINT, handle_sigint)

    cycle = 0
    while not shutdown:
        cycle += 1
        ts = datetime.now(timezone.utc).strftime("%H:%M:%S")
        print(f"{COLORS['DIM']}--- scan #{cycle} at {ts} UTC ---{COLORS['RESET']}")

        for coin in coins:
            try:
                scan_coin(coin, timeframes, tracker, file_loggers, log_dir)
            except Exception as e:
                print(f"  ERROR scanning {coin}: {e}", file=sys.stderr)

        if not shutdown:
            # Sleep in 1-second increments so SIGINT is handled promptly
            for _ in range(interval * 60):
                if shutdown:
                    break
                try:
                    time.sleep(1)
                except KeyboardInterrupt:
                    shutdown = True
                    print(f"\n{COLORS['DIM']}Shutting down...{COLORS['RESET']}")

    print("Bot stopped.")


if __name__ == "__main__":
    main()
