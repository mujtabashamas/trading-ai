#!/usr/bin/env python3
"""Top Token Bot — Solana meme coin signal scanner.

Discovers trending pools on GeckoTerminal, runs Supertrend + EMA strategy,
stores signals in MongoDB, and optionally sends Slack notifications.

Usage:
    python bot.py                     # Run bot with scheduler
    python bot.py --once              # Run one scan cycle and exit
    python bot.py --token ADDR NET    # Analyze a single token
"""

import json
import os
import sys
import time
import schedule
from datetime import datetime, timezone

from config import (
    logger, MAX_TOKENS_TO_CHECK, TIMEFRAME, SCHEDULE_TIMES,
    MIN_TOKEN_AGE_HOURS, MAX_TOKEN_AGE_HOURS,
    MIN_MARKET_CAP_USD, MAX_MARKET_CAP_USD,
    MIN_LIQUIDITY_USD, MAX_LIQUIDITY_USD,
    MIN_24H_VOLUME_USD, MONGO_URI,
    STOP_LOSS_PCT, TRAILING_STOP_PCT, BLACKLISTED_TOKENS,
    PRICE_CHECK_INTERVAL_MIN,
)
from gecko import discover_pools, fetch_ohlcv
from strategy import check_signals
import slack
import db

# ---------------------------------------------------------------------------
# Trending tokens persistence (JSON file — lightweight, no DB needed)
# ---------------------------------------------------------------------------

TRENDING_FILE = os.path.join(os.path.dirname(__file__), "previous_trending.json")


def load_previous_trending() -> set:
    try:
        if os.path.exists(TRENDING_FILE):
            with open(TRENDING_FILE) as f:
                return {tuple(item) for item in json.load(f)}
    except Exception as e:
        logger.error(f"Error loading trending: {e}")
    return set()


def save_previous_trending(tokens: set):
    try:
        with open(TRENDING_FILE, "w") as f:
            json.dump([list(t) for t in tokens], f)
    except Exception as e:
        logger.error(f"Error saving trending: {e}")


# ---------------------------------------------------------------------------
# Token filtering
# ---------------------------------------------------------------------------

def filter_tokens(pools: list[dict]) -> list[dict]:
    """Filter pools by age, market cap, liquidity, volume, and blacklist."""
    filtered = []
    blacklisted = 0
    for p in pools:
        # Blacklist check (stablecoins, wrapped tokens)
        name = p.get("token_name", "")
        if name.upper() in {t.upper() for t in BLACKLISTED_TOKENS}:
            blacklisted += 1
            continue

        age, mcap, liq, vol = p["age_hours"], p["market_cap"], p["liquidity"], p["volume_24h"]
        if MIN_TOKEN_AGE_HOURS is not None and age < MIN_TOKEN_AGE_HOURS:
            continue
        if MAX_TOKEN_AGE_HOURS is not None and age > MAX_TOKEN_AGE_HOURS:
            continue
        if MIN_MARKET_CAP_USD is not None and mcap < MIN_MARKET_CAP_USD:
            continue
        if MAX_MARKET_CAP_USD is not None and mcap > MAX_MARKET_CAP_USD:
            continue
        if MIN_LIQUIDITY_USD is not None and liq < MIN_LIQUIDITY_USD:
            continue
        if MAX_LIQUIDITY_USD is not None and liq > MAX_LIQUIDITY_USD:
            continue
        if MIN_24H_VOLUME_USD is not None and vol < MIN_24H_VOLUME_USD:
            continue
        filtered.append(p)

    skipped = len(pools) - len(filtered)
    if skipped:
        logger.info(f"Filtered out {skipped}/{len(pools)} tokens (blacklisted: {blacklisted})")
    return filtered


# ---------------------------------------------------------------------------
# Main scan cycle
# ---------------------------------------------------------------------------

def scan():
    """Run one full scan cycle: discover → filter → analyze → signal."""
    logger.info("=" * 60)
    logger.info("Starting scan cycle")
    logger.info("=" * 60)

    # Load state
    prev_trending = load_previous_trending()

    # Get open signals from MongoDB
    open_sigs = db.get_open_signals()
    open_map = {f"{s['token_address']}:{s['network']}": s for s in open_sigs}

    # Discover trending pools
    pools = discover_pools(include_network_trending=False)
    if not pools:
        logger.warning("No trending pools found")
        return

    # Detect new trending tokens
    current_trending = {(p["token_address"], p["network"]) for p in pools}
    new_trending = current_trending - prev_trending
    save_previous_trending(current_trending)

    if new_trending:
        logger.info(f"New trending tokens: {len(new_trending)}")

    # Build pool lookup including tokens with open signals
    pool_map: dict[tuple, dict] = {}
    for p in pools:
        pool_map[(p["token_address"], p["network"])] = p

    # Ensure open-signal tokens are also checked
    for sig in open_sigs:
        key = (sig["token_address"], sig["network"])
        if key not in pool_map:
            pool_map[key] = {
                "token_address": sig["token_address"],
                "pool_address": sig["pool_address"],
                "token_name": sig["token_name"],
                "network": sig["network"],
                "liquidity": sig.get("liquidity", 0),
                "market_cap": sig.get("market_cap", 0),
                "volume_24h": sig.get("volume_24h", 0),
                "age_hours": sig.get("age_hours", 0),
            }

    # Filter
    all_pools = list(pool_map.values())
    filtered = filter_tokens(all_pools)
    logger.info(f"Analyzing {min(len(filtered), MAX_TOKENS_TO_CHECK)} tokens")

    for token in filtered[:MAX_TOKENS_TO_CHECK]:
        addr = token["token_address"]
        net = token["network"]
        name = token["token_name"]
        sig_key = f"{addr}:{net}"

        try:
            df = fetch_ohlcv(token["pool_address"], net)
            if df.empty or "Close" not in df.columns:
                logger.debug(f"  {name}: no data, skipping")
                continue

            result = check_signals(df, timeframe=TIMEFRAME)
            price = result["entry_price"]
            if price is None:
                continue

            existing = open_map.get(sig_key)
            is_new_trending = (addr, net) in new_trending

            # Determine signal reason
            signal_reason = None
            buy = result["buy_signal"]
            sell = result["sell_signal"]

            if buy and not existing:
                signal_reason = f"Strategy {result['strategy']}"
            elif is_new_trending and result["current_position"] == "buy" and not existing:
                buy = True
                signal_reason = "New Trending Entry"

            # --- BUY ---
            if buy and not existing:
                logger.info(f"  BUY {name} @ ${price} ({signal_reason})")
                slack.notify_buy(token, price, signal_reason)
                db.insert_signal(token, price, signal_reason)

            # --- RISK MANAGEMENT (check before strategy sell) ---
            elif existing:
                entry = existing["price_at_entry"]
                highest = existing.get("highest_high_since_entry", entry)
                pnl_pct = ((price - entry) / entry) * 100
                drawdown_from_high = ((highest - price) / highest) * 100 if highest > 0 else 0

                forced_sell = False
                sell_reason = ""

                # Hard stop-loss
                if pnl_pct <= -STOP_LOSS_PCT:
                    forced_sell = True
                    sell_reason = f"Stop-loss ({pnl_pct:+.1f}% < -{STOP_LOSS_PCT}%)"

                # Trailing stop (only if we were up at some point)
                elif highest > entry and drawdown_from_high >= TRAILING_STOP_PCT:
                    forced_sell = True
                    sell_reason = f"Trailing stop ({drawdown_from_high:.1f}% drop from ${highest:.8f})"

                # Strategy sell signal
                elif sell:
                    forced_sell = True
                    sell_reason = "Supertrend direction flip"

                if forced_sell:
                    logger.info(f"  SELL {name} @ ${price}  PnL={pnl_pct:+.2f}% [{sell_reason}]")
                    slack.notify_sell(name, net, entry, price, pnl_pct)
                    db.close_signal(addr, net, price, pnl_pct=pnl_pct, exit_reason=sell_reason)
                elif price > highest:
                    db.update_highest_high(addr, net, price)

            else:
                logger.debug(f"  {name}: no signal")

        except Exception as e:
            logger.error(f"  Error processing {name}: {e}")

    n_open = len(db.get_open_signals())
    logger.info(f"Scan complete. Open positions: {n_open}")


# ---------------------------------------------------------------------------
# Price monitoring (between strategy scans)
# ---------------------------------------------------------------------------

def check_prices():
    """Lightweight price check for open positions.

    Runs between full strategy scans to catch stop-loss and trailing stop
    exits sooner. Does NOT open new positions — only monitors existing ones.
    """
    open_sigs = db.get_open_signals()
    if not open_sigs:
        return

    logger.info(f"Price check: monitoring {len(open_sigs)} open positions")

    for sig in open_sigs:
        name = sig["token_name"]
        addr = sig["token_address"]
        net = sig["network"]
        pool = sig["pool_address"]

        try:
            df = fetch_ohlcv(pool, net)
            if df.empty or "Close" not in df.columns:
                logger.debug(f"  {name}: no price data")
                continue

            price = float(df["Close"].iloc[-1])
            entry = sig["price_at_entry"]
            highest = sig.get("highest_high_since_entry", entry)
            pnl_pct = ((price - entry) / entry) * 100
            drawdown_from_high = ((highest - price) / highest) * 100 if highest > 0 else 0

            forced_sell = False
            sell_reason = ""

            # Hard stop-loss
            if pnl_pct <= -STOP_LOSS_PCT:
                forced_sell = True
                sell_reason = f"Stop-loss ({pnl_pct:+.1f}% < -{STOP_LOSS_PCT}%)"

            # Trailing stop
            elif highest > entry and drawdown_from_high >= TRAILING_STOP_PCT:
                forced_sell = True
                sell_reason = f"Trailing stop ({drawdown_from_high:.1f}% drop from ${highest:.8f})"

            if forced_sell:
                logger.info(f"  SELL {name} @ ${price}  PnL={pnl_pct:+.2f}% [{sell_reason}]")
                slack.notify_sell(name, net, entry, price, pnl_pct)
                db.close_signal(addr, net, price, pnl_pct=pnl_pct, exit_reason=sell_reason)
            elif price > highest:
                db.update_highest_high(addr, net, price)
                logger.debug(f"  {name}: new high ${price}")
            else:
                logger.debug(f"  {name}: ${price} (PnL={pnl_pct:+.1f}%)")

        except Exception as e:
            logger.error(f"  Price check error for {name}: {e}")

    logger.info("Price check complete")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "--once":
        scan()
        return

    if len(sys.argv) >= 4 and sys.argv[1] == "--token":
        addr, net = sys.argv[2], sys.argv[3]
        logger.info(f"Analyzing single token: {addr} on {net}")
        df = fetch_ohlcv(addr, net)
        if not df.empty:
            result = check_signals(df, timeframe=TIMEFRAME)
            logger.info(f"Result: {json.dumps(result, indent=2, default=str)}")
        return

    # --- Scheduled mode ---
    logger.info("Top Token Bot starting")
    logger.info(f"Networks: {', '.join(__import__('config').NETWORKS)}")
    logger.info(f"Timeframe: {TIMEFRAME}")
    logger.info(f"MongoDB: {'connected' if MONGO_URI else 'not configured'}")
    logger.info(f"Schedule: {', '.join(SCHEDULE_TIMES)} UTC")
    logger.info(f"Price check interval: {PRICE_CHECK_INTERVAL_MIN}m")

    # Initial scan
    scan()

    # Schedule recurring scans
    for t in SCHEDULE_TIMES:
        schedule.every().day.at(t.strip()).do(scan)

    # Track last price check (initial scan already checked prices)
    last_price_check = time.time()

    logger.info("Scheduler running. Press Ctrl+C to stop.")
    try:
        while True:
            schedule.run_pending()

            # Periodic price monitoring for open positions
            now = time.time()
            if now - last_price_check >= PRICE_CHECK_INTERVAL_MIN * 60:
                try:
                    check_prices()
                except Exception as e:
                    logger.error(f"Price check failed: {e}")
                last_price_check = time.time()

            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Bot stopped.")


if __name__ == "__main__":
    main()
