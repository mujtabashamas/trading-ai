#!/usr/bin/env python3
"""Prefill whale trade history from Hyperliquid API into MongoDB."""
import time
from datetime import datetime, timezone, timedelta

import certifi
from pymongo import MongoClient

from hl_bot_scanner.hl_api import get_user_fills
from hl_bot_monitor.config import (
    MONGO_URI, MONGO_DB, WHALE_WALLETS,
    WHALE_WALLETS_COLLECTION, WHALE_TRADES_COLLECTION,
    LAST_SEEN_COLLECTION,
)

PKT = timezone(timedelta(hours=5))


def prefill_whale_data(days_back=30):
    """Fetch historical trades for all whale wallets and save to MongoDB."""
    client = MongoClient(MONGO_URI, tlsCAFile=certifi.where())
    db = client[MONGO_DB]

    whale_col = db[WHALE_WALLETS_COLLECTION]
    trades_col = db[WHALE_TRADES_COLLECTION]
    last_seen_col = db[LAST_SEEN_COLLECTION]

    end = int(time.time() * 1000)
    start = end - (days_back * 24 * 60 * 60 * 1000)

    print(f"Prefilling whale data ({days_back} days back)...")
    print(f"Whale wallets: {len(WHALE_WALLETS)}\n")

    for whale in WHALE_WALLETS:
        wallet = whale["wallet"]
        label = whale.get("label", "Whale")
        short = f"{wallet[:6]}...{wallet[-4:]}"

        print(f"  {label} ({short}):")

        # Save whale wallet info
        whale_col.update_one(
            {"wallet": wallet},
            {"$set": {**whale, "updated_at": datetime.now(timezone.utc).isoformat()}},
            upsert=True,
        )

        # Fetch all fills
        try:
            fills = get_user_fills(wallet, start, end)
        except Exception as e:
            print(f"    [!] Error: {e}")
            continue

        if not fills:
            print(f"    No trades found in last {days_back} days")
            continue

        # Group by coin for summary
        coins = {}
        for f in fills:
            c = f.get("coin", "?")
            if c not in coins:
                coins[c] = {"count": 0, "pnl": 0}
            coins[c]["count"] += 1
            coins[c]["pnl"] += float(f.get("closedPnl", "0"))

        # Save all trades to MongoDB
        saved = 0
        for f in fills:
            trade_time = f["time"]
            utc_time = datetime.fromtimestamp(trade_time / 1000, tz=timezone.utc)
            pkt_time = utc_time.astimezone(PKT)

            result = trades_col.update_one(
                {"wallet": wallet, "tid": f.get("tid", f"{trade_time}_{f.get('coin','')}_{f.get('px','')}_{f.get('sz','')}")},
                {"$set": {
                    "wallet": wallet,
                    "label": label,
                    "coin": f.get("coin", ""),
                    "side": f.get("side", ""),
                    "dir": f.get("dir", ""),
                    "px": f.get("px", ""),
                    "sz": f.get("sz", ""),
                    "closedPnl": f.get("closedPnl", "0"),
                    "time": trade_time,
                    "time_utc": utc_time.isoformat(),
                    "time_pkt": pkt_time.strftime("%Y-%m-%d %H:%M:%S PKT"),
                    "hash": f.get("hash", ""),
                    "oid": f.get("oid", ""),
                    "crossed": f.get("crossed", ""),
                    "fee": f.get("fee", ""),
                    "feeToken": f.get("feeToken", ""),
                    "tid": f.get("tid", ""),
                    "startPosition": f.get("startPosition", ""),
                    "saved_at": datetime.now(timezone.utc).isoformat(),
                }},
                upsert=True,
            )
            if result.upserted_id:
                saved += 1

        # Update whale wallet stats
        pipeline = [
            {"$match": {"wallet": wallet}},
            {"$group": {
                "_id": None,
                "total_trades": {"$sum": 1},
                "total_pnl": {"$sum": {"$toDouble": "$closedPnl"}},
            }},
        ]
        stats = list(trades_col.aggregate(pipeline))
        if stats:
            whale_col.update_one(
                {"wallet": wallet},
                {"$set": {"total_trades": stats[0]["total_trades"], "total_pnl": stats[0]["total_pnl"]}},
            )

        # Update last_seen so monitor doesn't re-notify
        latest_time = max(f["time"] for f in fills)
        last_seen_col.update_one(
            {"wallet": wallet},
            {"$set": {"wallet": wallet, "last_trade_time": latest_time, "updated_at": datetime.now(timezone.utc).isoformat()}},
            upsert=True,
        )

        print(f"    {len(fills)} trades fetched, {saved} new saved to DB")
        print(f"    Coins: {', '.join(f'{c}: {d['count']} (${d['pnl']:+.2f})' for c, d in sorted(coins.items(), key=lambda x: -x[1]['pnl']))}")
        print()
        time.sleep(0.5)

    total_trades = trades_col.count_documents({})
    print(f"Done! Total whale trades in DB: {total_trades}")
    client.close()


if __name__ == "__main__":
    prefill_whale_data()
