#!/usr/bin/env python3
"""Hyperliquid ZEC Bot Scanner.

Scans Hyperliquid for ZEC trading bots by:
1. Discovering wallet addresses from recent trades
2. Fetching each wallet's ZEC fill history
3. Scoring wallets for bot-like behavior
4. Saving high-scoring wallets to MongoDB

Usage: python -m hl_bot_scanner.scanner
"""
import sys
import time
from datetime import datetime, timezone

import certifi
from pymongo import MongoClient

from hl_bot_scanner.config import (
    MONGO_URI, MONGO_DB, MONGO_COLLECTION,
    COIN, BOT_SCORE_THRESHOLD,
)
from hl_bot_scanner.hl_api import get_user_fills
from hl_bot_scanner.wallet_discovery import discover_wallets
from hl_bot_scanner.scoring import score_wallet

RATE_LIMIT_DELAY = 0.3


def filter_coin_fills(fills: list, coin: str) -> list:
    """Filter fills to only those for the target coin."""
    return [f for f in fills if f.get("coin", "").upper() == coin.upper()]


def scan():
    """Main scan routine."""
    print(f"\n{'='*60}")
    print(f"  Hyperliquid ZEC Bot Scanner")
    print(f"  {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}")
    print(f"{'='*60}\n")

    # Step 1: Discover wallets
    print("[1/4] Discovering wallets...")
    wallets = discover_wallets(COIN)
    if not wallets:
        print("No wallets found. Check API connectivity.")
        sys.exit(1)
    print(f"  Found {len(wallets)} unique wallets\n")

    # Step 2: Fetch fills for each wallet
    print("[2/4] Fetching ZEC fills for each wallet...")
    end_time = int(time.time() * 1000)
    start_time = end_time - (30 * 24 * 60 * 60 * 1000)  # 30 days

    wallet_fills = {}
    for i, wallet in enumerate(wallets, 1):
        try:
            fills = get_user_fills(wallet, start_time, end_time)
            zec_fills = filter_coin_fills(fills, COIN)
            if zec_fills:
                wallet_fills[wallet] = zec_fills
                print(f"  [{i}/{len(wallets)}] {wallet[:10]}... -> {len(zec_fills)} ZEC fills")
            else:
                print(f"  [{i}/{len(wallets)}] {wallet[:10]}... -> no ZEC fills")
            time.sleep(RATE_LIMIT_DELAY)
        except Exception as e:
            print(f"  [{i}/{len(wallets)}] {wallet[:10]}... -> error: {e}")
            continue

    if not wallet_fills:
        print("No ZEC fills found for any wallet.")
        sys.exit(0)
    print(f"\n  {len(wallet_fills)} wallets with ZEC activity\n")

    # Step 3: Score wallets
    print("[3/4] Scoring wallets...")
    results = []
    for wallet, fills in wallet_fills.items():
        scores = score_wallet(fills)
        scores["wallet"] = wallet
        scores["last_scanned"] = datetime.now(timezone.utc).isoformat()
        results.append(scores)

    results.sort(key=lambda r: r["bot_score"], reverse=True)

    # Print summary table
    print(f"\n{'Wallet':<14} {'Score':>6} {'Tr/Day':>7} {'WinR':>6} {'PnL':>10} {'Pattern':<20}")
    print("-" * 70)
    for r in results:
        w = r["wallet"][:6] + "..." + r["wallet"][-4:]
        marker = " *" if r["bot_score"] >= BOT_SCORE_THRESHOLD else ""
        print(f"{w:<14} {r['bot_score']:>6.1f} {r['trades_per_day']:>7.1f} "
              f"{r['win_rate']:>5.1%} {r['total_pnl']:>10.2f} {r['pattern_type']:<20}{marker}")

    # Step 4: Save to MongoDB
    bots = [r for r in results if r["bot_score"] >= BOT_SCORE_THRESHOLD]
    print(f"\n[4/4] Saving {len(bots)} bots (score >= {BOT_SCORE_THRESHOLD}) to MongoDB...")

    if bots:
        client = MongoClient(MONGO_URI, tlsCAFile=certifi.where())
        db = client[MONGO_DB]
        col = db[MONGO_COLLECTION]

        for bot in bots:
            col.update_one(
                {"wallet": bot["wallet"]},
                {"$set": bot},
                upsert=True,
            )
        print(f"  Saved/updated {len(bots)} bot entries")
        client.close()
    else:
        print("  No bots above threshold to save")

    print(f"\nDone! {len(bots)}/{len(results)} wallets classified as bots.\n")


if __name__ == "__main__":
    scan()
