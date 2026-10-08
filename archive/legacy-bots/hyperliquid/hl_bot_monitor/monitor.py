#!/usr/bin/env python3
"""HL Bot Trade Monitor — watches ZEC bot wallets for new trades."""
import signal
import sys
import time
from datetime import datetime, timezone, timedelta

import certifi
from pymongo import MongoClient

from hl_bot_scanner.hl_api import get_user_fills
from hl_bot_monitor.config import (
    MONGO_URI, MONGO_DB,
    LAST_SEEN_COLLECTION, WHALE_WALLETS_COLLECTION, WHALE_TRADES_COLLECTION,
    COIN, CHECK_INTERVAL, RATE_LIMIT_DELAY,
    WHALE_WALLETS,
)
from hl_bot_monitor.notifier import send_slack_notification, send_startup_message

running = True


def handle_shutdown(signum, frame):
    global running
    print("\nShutting down gracefully...")
    running = False


def get_mongo_client():
    return MongoClient(MONGO_URI, tlsCAFile=certifi.where())


def get_last_seen(db, wallet: str) -> int:
    """Get the last seen trade timestamp for a wallet. Returns 0 if never seen."""
    doc = db[LAST_SEEN_COLLECTION].find_one({"wallet": wallet})
    return doc.get("last_trade_time", 0) if doc else 0


def update_last_seen(db, wallet: str, last_trade_time: int):
    """Update the last seen trade timestamp for a wallet."""
    db[LAST_SEEN_COLLECTION].update_one(
        {"wallet": wallet},
        {"$set": {"wallet": wallet, "last_trade_time": last_trade_time, "updated_at": datetime.now(timezone.utc).isoformat()}},
        upsert=True,
    )


def save_whale_wallets(db):
    """Save whale wallet config to MongoDB for the dashboard."""
    col = db[WHALE_WALLETS_COLLECTION]
    for whale in WHALE_WALLETS:
        col.update_one(
            {"wallet": whale["wallet"]},
            {"$set": {**whale, "updated_at": datetime.now(timezone.utc).isoformat()}},
            upsert=True,
        )


def save_whale_trades(db, wallet: str, bot_info: dict, trades: list):
    """Save whale trades to MongoDB for the dashboard."""
    if not trades:
        return
    col = db[WHALE_TRADES_COLLECTION]
    label = bot_info.get("label", "")
    for t in trades:
        trade_time = t["time"]
        utc_time = datetime.fromtimestamp(trade_time / 1000, tz=timezone.utc)
        pkt_tz = timezone(timedelta(hours=5))
        pkt_time = utc_time.astimezone(pkt_tz)
        col.update_one(
            {"wallet": wallet, "tid": t.get("tid", f"{trade_time}_{t.get('coin','')}_{t.get('px','')}_{t.get('sz','')}")},
            {"$set": {
                "wallet": wallet,
                "label": label,
                "coin": t.get("coin", ""),
                "side": t.get("side", ""),
                "dir": t.get("dir", ""),
                "px": t.get("px", ""),
                "sz": t.get("sz", ""),
                "closedPnl": t.get("closedPnl", "0"),
                "time": trade_time,
                "time_utc": utc_time.isoformat(),
                "time_pkt": pkt_time.strftime("%Y-%m-%d %H:%M:%S PKT"),
                "hash": t.get("hash", ""),
                "oid": t.get("oid", ""),
                "crossed": t.get("crossed", ""),
                "fee": t.get("fee", ""),
                "feeToken": t.get("feeToken", ""),
                "tid": t.get("tid", ""),
                "startPosition": t.get("startPosition", ""),
                "saved_at": datetime.now(timezone.utc).isoformat(),
            }},
            upsert=True,
        )
    # Update whale wallet stats
    pipeline = [
        {"$match": {"wallet": wallet}},
        {"$group": {
            "_id": None,
            "total_trades": {"$sum": 1},
            "total_pnl": {"$sum": {"$toDouble": "$closedPnl"}},
        }},
    ]
    stats = list(col.aggregate(pipeline))
    if stats:
        db[WHALE_WALLETS_COLLECTION].update_one(
            {"wallet": wallet},
            {"$set": {"total_trades": stats[0]["total_trades"], "total_pnl": stats[0]["total_pnl"]}},
        )


def check_wallet(db, bot_info: dict, all_coins: bool = False) -> int:
    """Check a wallet for new trades. Returns count of new trades found."""
    wallet = bot_info["wallet"]
    last_seen_time = get_last_seen(db, wallet)

    # Fetch fills since last check (or last 1 hour if first run)
    if last_seen_time == 0:
        start_time = int(time.time() * 1000) - (60 * 60 * 1000)  # 1 hour ago
    else:
        start_time = last_seen_time + 1  # +1ms to avoid duplicate

    end_time = int(time.time() * 1000)

    try:
        fills = get_user_fills(wallet, start_time, end_time)
    except Exception as e:
        print(f"  [!] Error fetching fills for {wallet[:10]}...: {e}")
        return 0

    # Filter to ZEC only, unless tracking all coins
    if all_coins:
        filtered = fills
    else:
        filtered = [f for f in fills if f.get("coin", "").upper() == COIN.upper()]

    if not filtered:
        return 0

    # Find trades newer than last_seen_time
    new_trades = [f for f in filtered if f["time"] > last_seen_time]

    if not new_trades:
        return 0

    # Sort by time ascending (oldest first)
    new_trades.sort(key=lambda f: f["time"])

    # Save whale trades to DB
    if all_coins:
        save_whale_trades(db, wallet, bot_info, new_trades)

    # Send notification for each new trade
    for trade in new_trades:
        send_slack_notification(wallet, bot_info, trade)

    # Update last seen to the most recent trade time
    latest_time = max(t["time"] for t in new_trades)
    update_last_seen(db, wallet, latest_time)

    return len(new_trades)


def run_check(db) -> int:
    """Run a single check cycle across whale wallets. Returns total new trades."""
    total_new = 0

    if not WHALE_WALLETS:
        print("  No whale wallets configured.")
        return 0

    for whale in WHALE_WALLETS:
        wallet = whale["wallet"]
        label = whale.get("label", wallet[:10])
        short = f"{wallet[:6]}...{wallet[-4:]}"
        new_count = check_wallet(db, whale, all_coins=True)
        if new_count > 0:
            print(f"  [WHALE] {label} ({short}) -> {new_count} new trade(s)!")
            total_new += new_count
        else:
            print(f"  [WHALE] {label} ({short}) -> no new trades")
        time.sleep(RATE_LIMIT_DELAY)

    return total_new


def main():
    global running
    signal.signal(signal.SIGINT, handle_shutdown)
    signal.signal(signal.SIGTERM, handle_shutdown)

    print(f"\n{'='*60}")
    print(f"  HL Bot Trade Monitor")
    print(f"  {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    print(f"  Checking every {CHECK_INTERVAL}s ({CHECK_INTERVAL // 60} min)")
    print(f"{'='*60}\n")

    client = get_mongo_client()
    db = client[MONGO_DB]

    if not WHALE_WALLETS:
        print("No whale wallets configured in config.py. Add wallets to WHALE_WALLETS.")
        sys.exit(1)

    # Save whale wallet config to DB for dashboard
    save_whale_wallets(db)

    print(f"Monitoring {len(WHALE_WALLETS)} whale wallet(s):\n")
    for wh in WHALE_WALLETS:
        w = wh["wallet"]
        print(f"  {wh.get('label', 'Whale')} — {w[:6]}...{w[-4:]}")
        print(f"    https://app.hyperliquid.xyz/explorer/address/{w}")
    print()

    send_startup_message(len(WHALE_WALLETS))

    # Main loop
    cycle = 0
    while running:
        cycle += 1
        now = datetime.now(timezone.utc).strftime("%H:%M:%S UTC")
        print(f"--- Check #{cycle} at {now} ---")

        total = run_check(db)
        print(f"  Total new trades: {total}\n")

        # Wait for next check
        for _ in range(CHECK_INTERVAL):
            if not running:
                break
            time.sleep(1)

    client.close()
    print("Monitor stopped.")


if __name__ == "__main__":
    main()
