# Hyperliquid ZEC Bot Scanner — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a manual Python script that scans Hyperliquid ZEC trades, identifies bot wallets by scoring frequency/win-rate/patterns, saves to MongoDB, and displays results on the existing dashboard.

**Architecture:** Python scanner fetches ZEC trade data from Hyperliquid's public API (explorer blocks + userFillsByTime), scores wallets for bot-like behavior, upserts results to MongoDB `hl-signals.zec_bots`. Dashboard gets a new API route + "ZEC Bots" tab on the existing Hyperliquid page.

**Tech Stack:** Python (requests, pymongo), Next.js dashboard (existing), MongoDB (existing `hl-signals` db)

> Historical plan note: this implementation plan predates the workspace reorganization. Current scanner paths are under `bots/hyperliquid/hl_bot_scanner/`; dashboard paths are under `apps/dashboard/`.

---

### Task 1: Project Setup & API Discovery Script

**Files:**
- Create: `hl_bot_scanner/__init__.py`
- Create: `hl_bot_scanner/config.py`
- Create: `hl_bot_scanner/hl_api.py`

**Step 1: Create project directory and config**

```bash
mkdir -p hl_bot_scanner
```

`hl_bot_scanner/__init__.py` — empty file

`hl_bot_scanner/config.py`:
```python
import os

HL_API_URL = "https://api.hyperliquid.xyz/info"
HL_EXPLORER_URL = "https://api.hyperliquid.xyz/explorer"
MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = "hl-signals"
MONGO_COLLECTION = "zec_bots"
COIN = "ZEC"
BOT_SCORE_THRESHOLD = 40
```

**Step 2: Create HL API wrapper**

`hl_bot_scanner/hl_api.py`:
```python
import requests
import time

HL_INFO_URL = "https://api.hyperliquid.xyz/info"

def get_recent_trades(coin: str) -> list:
    """Get recent trades for a coin (no wallet addresses)."""
    resp = requests.post(HL_INFO_URL, json={"type": "recentTrades", "coin": coin})
    resp.raise_for_status()
    return resp.json()

def get_user_fills(user: str, start_time: int, end_time: int | None = None) -> list:
    """Get fills for a specific user within a time range. Max 2000 per call."""
    payload = {
        "type": "userFillsByTime",
        "user": user,
        "startTime": start_time,
    }
    if end_time:
        payload["endTime"] = end_time
    resp = requests.post(HL_INFO_URL, json=payload)
    resp.raise_for_status()
    return resp.json()

def get_user_state(user: str) -> dict:
    """Get a user's current clearinghouse state (positions, margin, etc.)."""
    resp = requests.post(HL_INFO_URL, json={"type": "clearinghouseState", "user": user})
    resp.raise_for_status()
    return resp.json()

def get_meta() -> dict:
    """Get exchange metadata (coin list, decimals, etc.)."""
    resp = requests.post(HL_INFO_URL, json={"type": "meta"})
    resp.raise_for_status()
    return resp.json()
```

**Step 3: Test API connectivity**

```bash
cd ~/acme/trading-ai
python -c "
from hl_bot_scanner.hl_api import get_recent_trades, get_meta
trades = get_recent_trades('ZEC')
print(f'Got {len(trades)} recent ZEC trades')
if trades:
    print('Sample:', trades[0])
meta = get_meta()
coins = [u['name'] for u in meta['universe']]
print(f'ZEC in meta: {\"ZEC\" in coins}')
"
```

Expected: Shows recent ZEC trades and confirms ZEC exists in metadata.

**Step 4: Commit**

```bash
git add hl_bot_scanner/
git commit -m "feat: add HL bot scanner project skeleton with API wrapper"
```

---

### Task 2: Wallet Discovery via Explorer Blocks

**Files:**
- Modify: `hl_bot_scanner/hl_api.py` (add explorer functions)
- Create: `hl_bot_scanner/wallet_discovery.py`

**Step 1: Add explorer API functions to hl_api.py**

Append to `hl_bot_scanner/hl_api.py`:
```python
HL_EXPLORER_URL = "https://api.hyperliquid.xyz/explorer"

def get_block_details(height: int) -> dict:
    """Get block details including transactions with user addresses."""
    resp = requests.post(HL_EXPLORER_URL, json={"type": "blockDetails", "blockHeight": height})
    resp.raise_for_status()
    return resp.json()

def get_latest_block_height() -> int:
    """Get the latest block height from the explorer."""
    resp = requests.post(HL_EXPLORER_URL, json={"type": "blockList"})
    resp.raise_for_status()
    blocks = resp.json()
    if blocks:
        return blocks[0]["height"]
    raise ValueError("No blocks returned")

def get_tx_details(tx_hash: str) -> dict:
    """Get transaction details by hash."""
    resp = requests.post(HL_EXPLORER_URL, json={"type": "txDetails", "hash": tx_hash})
    resp.raise_for_status()
    return resp.json()
```

**Step 2: Create wallet discovery module**

`hl_bot_scanner/wallet_discovery.py`:
```python
"""Discover ZEC trader wallets from Hyperliquid on-chain data.

Strategy: Scan explorer blocks for ZEC trades, extract wallet addresses
from transaction details. Falls back to userFills if explorer doesn't
expose wallet addresses directly.
"""
import time
from hl_bot_scanner.hl_api import (
    get_block_details,
    get_latest_block_height,
    get_tx_details,
    get_recent_trades,
    get_user_fills,
)

RATE_LIMIT_DELAY = 0.25  # seconds between API calls


def discover_wallets_from_blocks(coin: str, num_blocks: int = 200) -> set:
    """Scan recent blocks for trades involving `coin`, return set of wallet addresses."""
    wallets = set()
    try:
        latest = get_latest_block_height()
    except Exception as e:
        print(f"[!] Could not get latest block: {e}")
        return wallets

    print(f"Scanning {num_blocks} blocks from height {latest}...")
    for height in range(latest, max(latest - num_blocks, 0), -1):
        try:
            block = get_block_details(height)
            # Look for trades/fills involving our coin
            for tx in block.get("txs", []):
                # Explorer block txs may contain trade actions with user addresses
                action = tx.get("action", {})
                if isinstance(action, dict):
                    # Check if this is a trade involving our coin
                    coin_field = action.get("coin", action.get("asset", ""))
                    if coin.upper() in str(coin_field).upper():
                        user = tx.get("user", "")
                        if user:
                            wallets.add(user.lower())
            time.sleep(RATE_LIMIT_DELAY)
        except Exception as e:
            print(f"  Block {height}: error - {e}")
            continue

    print(f"Found {len(wallets)} unique wallets from blocks")
    return wallets


def discover_wallets_from_tx_hashes(coin: str) -> set:
    """Fallback: get recent trades, then look up tx details for wallet addresses."""
    wallets = set()
    trades = get_recent_trades(coin)
    print(f"Got {len(trades)} recent {coin} trades, looking up tx details...")

    seen_hashes = set()
    for trade in trades:
        tx_hash = trade.get("hash", trade.get("tid", ""))
        if not tx_hash or tx_hash in seen_hashes:
            continue
        seen_hashes.add(tx_hash)
        try:
            tx = get_tx_details(str(tx_hash))
            user = tx.get("user", "")
            if user:
                wallets.add(user.lower())
            # Check side_info if present
            for side in tx.get("side_info", []):
                if isinstance(side, dict) and side.get("user"):
                    wallets.add(side["user"].lower())
            time.sleep(RATE_LIMIT_DELAY)
        except Exception as e:
            continue

    print(f"Found {len(wallets)} unique wallets from tx lookups")
    return wallets


def discover_wallets(coin: str, num_blocks: int = 200) -> set:
    """Try block scanning first, fall back to tx hash lookups."""
    wallets = discover_wallets_from_blocks(coin, num_blocks)
    if len(wallets) < 5:
        print("Few wallets from blocks, trying tx hash fallback...")
        wallets |= discover_wallets_from_tx_hashes(coin)
    return wallets
```

**Step 3: Test wallet discovery**

```bash
python -c "
from hl_bot_scanner.wallet_discovery import discover_wallets
wallets = discover_wallets('ZEC', num_blocks=50)
print(f'Total wallets found: {len(wallets)}')
for w in list(wallets)[:5]:
    print(f'  {w}')
"
```

Expected: Prints discovered wallet addresses. Numbers may vary — if zero, we'll need to adjust the parsing logic based on actual API response structure.

**Step 4: Commit**

```bash
git add hl_bot_scanner/
git commit -m "feat: add wallet discovery via explorer blocks and tx lookups"
```

---

### Task 3: Bot Scoring Engine

**Files:**
- Create: `hl_bot_scanner/scoring.py`

**Step 1: Create the scoring module**

`hl_bot_scanner/scoring.py`:
```python
"""Score wallets for bot-like trading behavior on ZEC."""
import statistics
from datetime import datetime, timezone


def score_frequency(fills: list) -> tuple[float, float]:
    """Score based on trades per day. Returns (score 0-100, trades_per_day)."""
    if len(fills) < 2:
        return 0.0, 0.0

    times = sorted(f["time"] / 1000 for f in fills)  # ms to seconds
    span_days = max((times[-1] - times[0]) / 86400, 1)
    trades_per_day = len(fills) / span_days

    # 5+ trades/day = 50, 20+ = 80, 50+ = 100
    if trades_per_day >= 50:
        score = 100
    elif trades_per_day >= 20:
        score = 80 + (trades_per_day - 20) / 30 * 20
    elif trades_per_day >= 5:
        score = 50 + (trades_per_day - 5) / 15 * 30
    else:
        score = trades_per_day / 5 * 50

    return min(score, 100), trades_per_day


def score_win_rate(fills: list) -> tuple[float, float]:
    """Score based on % of profitable trades. Returns (score 0-100, win_rate)."""
    pnl_values = []
    for f in fills:
        pnl = f.get("closedPnl")
        if pnl is not None:
            try:
                pnl_values.append(float(pnl))
            except (ValueError, TypeError):
                continue

    if not pnl_values:
        return 0.0, 0.0

    wins = sum(1 for p in pnl_values if p > 0)
    win_rate = wins / len(pnl_values)

    # Direct mapping: win_rate * 100 = score
    return min(win_rate * 100, 100), win_rate


def score_patterns(fills: list) -> tuple[float, str, float, float]:
    """Score based on regularity of timing and sizing.
    Returns (score 0-100, pattern_type, avg_interval_min, size_consistency).
    """
    if len(fills) < 3:
        return 0.0, "insufficient_data", 0.0, 0.0

    # Timing regularity
    times = sorted(f["time"] for f in fills)
    intervals = [(times[i+1] - times[i]) / 60000 for i in range(len(times)-1)]  # minutes

    avg_interval = statistics.mean(intervals) if intervals else 0
    interval_stdev = statistics.stdev(intervals) if len(intervals) > 1 else float("inf")
    interval_cv = (interval_stdev / avg_interval) if avg_interval > 0 else float("inf")

    # Lower CV = more regular timing (CV < 0.3 is very regular)
    timing_score = max(0, 100 - interval_cv * 100) if interval_cv < 1 else 0

    # Size regularity
    sizes = []
    for f in fills:
        try:
            sizes.append(abs(float(f.get("sz", 0))))
        except (ValueError, TypeError):
            continue

    if len(sizes) > 1:
        avg_size = statistics.mean(sizes)
        size_stdev = statistics.stdev(sizes)
        size_cv = (size_stdev / avg_size) if avg_size > 0 else float("inf")
        size_score = max(0, 100 - size_cv * 100) if size_cv < 1 else 0
        size_consistency = max(0, 1 - size_cv)
    else:
        size_score = 0
        size_consistency = 0

    # Combined pattern score
    pattern_score = (timing_score * 0.6 + size_score * 0.4)

    # Determine pattern type
    if timing_score > 60 and size_score > 60:
        pattern_type = "fixed_interval_fixed_size"
    elif timing_score > 60:
        pattern_type = "fixed_interval"
    elif size_score > 60:
        pattern_type = "fixed_size"
    elif pattern_score > 30:
        pattern_type = "semi_regular"
    else:
        pattern_type = "irregular"

    return min(pattern_score, 100), pattern_type, avg_interval, size_consistency


def score_wallet(fills: list) -> dict:
    """Compute overall bot score for a wallet's fills.
    Returns dict with all scoring details.
    """
    freq_score, trades_per_day = score_frequency(fills)
    win_score, win_rate = score_win_rate(fills)
    pattern_score, pattern_type, avg_interval, size_consistency = score_patterns(fills)

    bot_score = (freq_score * 0.3) + (win_score * 0.3) + (pattern_score * 0.4)

    # Total PnL
    total_pnl = 0.0
    for f in fills:
        try:
            total_pnl += float(f.get("closedPnl", 0))
        except (ValueError, TypeError):
            continue

    # Average trade size
    sizes = []
    for f in fills:
        try:
            sizes.append(abs(float(f.get("sz", 0))))
        except (ValueError, TypeError):
            continue
    avg_trade_size = statistics.mean(sizes) if sizes else 0

    # Time range
    times = [f["time"] for f in fills]
    first_seen = datetime.fromtimestamp(min(times) / 1000, tz=timezone.utc).isoformat()
    last_seen = datetime.fromtimestamp(max(times) / 1000, tz=timezone.utc).isoformat()

    # Sample trades (last 5)
    sorted_fills = sorted(fills, key=lambda f: f["time"], reverse=True)
    sample_trades = [
        {
            "time": f["time"],
            "side": f.get("side", ""),
            "px": f.get("px", ""),
            "sz": f.get("sz", ""),
            "closedPnl": f.get("closedPnl", "0"),
        }
        for f in sorted_fills[:5]
    ]

    return {
        "bot_score": round(bot_score, 1),
        "total_trades": len(fills),
        "trades_per_day": round(trades_per_day, 1),
        "win_rate": round(win_rate, 3),
        "total_pnl": round(total_pnl, 2),
        "avg_trade_size": round(avg_trade_size, 4),
        "pattern_type": pattern_type,
        "avg_interval_min": round(avg_interval, 1),
        "size_consistency": round(size_consistency, 3),
        "first_seen": first_seen,
        "last_seen": last_seen,
        "sample_trades": sample_trades,
    }
```

**Step 2: Test scoring with mock data**

```bash
python -c "
from hl_bot_scanner.scoring import score_wallet
# Mock fills - a bot-like pattern (regular intervals, consistent sizes)
import time
base = int(time.time() * 1000)
fills = [
    {'time': base - i * 900000, 'sz': '1.5', 'px': '25.0', 'side': 'B', 'closedPnl': '2.50'}
    for i in range(50)
]
result = score_wallet(fills)
print(f'Bot score: {result[\"bot_score\"]}')
print(f'Pattern: {result[\"pattern_type\"]}')
print(f'Trades/day: {result[\"trades_per_day\"]}')
print(f'Win rate: {result[\"win_rate\"]}')
assert result['bot_score'] > 60, 'Regular pattern should score high'
print('PASS')
"
```

Expected: High bot score for regular pattern data.

**Step 3: Commit**

```bash
git add hl_bot_scanner/scoring.py
git commit -m "feat: add bot scoring engine (frequency, win rate, patterns)"
```

---

### Task 4: Main Scanner Script

**Files:**
- Create: `hl_bot_scanner/scanner.py`

**Step 1: Create the main scanner**

`hl_bot_scanner/scanner.py`:
```python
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

from pymongo import MongoClient

from hl_bot_scanner.config import (
    MONGO_URI, MONGO_DB, MONGO_COLLECTION,
    COIN, BOT_SCORE_THRESHOLD,
)
from hl_bot_scanner.hl_api import get_user_fills
from hl_bot_scanner.wallet_discovery import discover_wallets
from hl_bot_scanner.scoring import score_wallet

RATE_LIMIT_DELAY = 0.3  # seconds between userFills calls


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
    wallets = discover_wallets(COIN, num_blocks=500)
    if not wallets:
        print("No wallets found. Try increasing num_blocks or check API connectivity.")
        sys.exit(1)
    print(f"  Found {len(wallets)} unique wallets\n")

    # Step 2: Fetch fills for each wallet
    print("[2/4] Fetching ZEC fills for each wallet...")
    # Look back 30 days
    end_time = int(time.time() * 1000)
    start_time = end_time - (30 * 24 * 60 * 60 * 1000)

    wallet_fills = {}
    for i, wallet in enumerate(wallets, 1):
        try:
            fills = get_user_fills(wallet, start_time, end_time)
            zec_fills = filter_coin_fills(fills, COIN)
            if zec_fills:
                wallet_fills[wallet] = zec_fills
                print(f"  [{i}/{len(wallets)}] {wallet[:10]}... → {len(zec_fills)} ZEC fills")
            else:
                print(f"  [{i}/{len(wallets)}] {wallet[:10]}... → no ZEC fills")
            time.sleep(RATE_LIMIT_DELAY)
        except Exception as e:
            print(f"  [{i}/{len(wallets)}] {wallet[:10]}... → error: {e}")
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

    # Sort by bot_score descending
    results.sort(key=lambda r: r["bot_score"], reverse=True)

    # Print summary table
    print(f"\n{'Wallet':<14} {'Score':>6} {'Tr/Day':>7} {'WinR':>6} {'PnL':>10} {'Pattern':<20}")
    print("-" * 70)
    for r in results:
        w = r["wallet"][:6] + "..." + r["wallet"][-4:]
        marker = " ★" if r["bot_score"] >= BOT_SCORE_THRESHOLD else ""
        print(f"{w:<14} {r['bot_score']:>6.1f} {r['trades_per_day']:>7.1f} "
              f"{r['win_rate']:>5.1%} {r['total_pnl']:>10.2f} {r['pattern_type']:<20}{marker}")

    # Step 4: Save to MongoDB
    bots = [r for r in results if r["bot_score"] >= BOT_SCORE_THRESHOLD]
    print(f"\n[4/4] Saving {len(bots)} bots (score >= {BOT_SCORE_THRESHOLD}) to MongoDB...")

    if bots:
        client = MongoClient(MONGO_URI)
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
```

Also create `hl_bot_scanner/__main__.py`:
```python
from hl_bot_scanner.scanner import scan
scan()
```

**Step 2: Test the scanner end-to-end**

```bash
cd ~/acme/trading-ai
python -m hl_bot_scanner.scanner
```

Expected: Discovers wallets, fetches fills, prints scoring table, saves to MongoDB. May need to adjust explorer block parsing based on actual response format.

**Step 3: Commit**

```bash
git add hl_bot_scanner/
git commit -m "feat: add main scanner script with MongoDB persistence"
```

---

### Task 5: Dashboard API Route

**Files:**
- Create: `dashboard/app/api/hyperliquid/bots/route.js`

**Step 1: Create the bots API route**

`dashboard/app/api/hyperliquid/bots/route.js`:
```javascript
import { NextResponse } from "next/server";
import { getDb } from "@/lib/mongodb";
import { checkAuth } from "@/lib/auth";

let cache = {};
const CACHE_TTL = 10000;

export async function GET(request) {
  const authErr = checkAuth(request);
  if (authErr) return authErr;

  const { searchParams } = new URL(request.url);
  const page = parseInt(searchParams.get("page") || "1");
  const limit = Math.min(parseInt(searchParams.get("limit") || "20"), 100);
  const sortBy = searchParams.get("sortBy") || "bot_score";
  const sortDir = searchParams.get("sortDir") === "asc" ? 1 : -1;
  const minScore = parseInt(searchParams.get("minScore") || "0");

  const skip = (page - 1) * limit;

  const cacheKey = `bots_${sortBy}_${sortDir}_${page}_${limit}_${minScore}`;
  const cached = cache[cacheKey];
  if (cached && Date.now() - cached.ts < CACHE_TTL) {
    return NextResponse.json(cached.data);
  }

  try {
    const db = await getDb("hl-signals");
    const col = db.collection("zec_bots");

    const query = minScore > 0 ? { bot_score: { $gte: minScore } } : {};

    const [bots, total] = await Promise.all([
      col.find(query).sort({ [sortBy]: sortDir }).skip(skip).limit(limit).toArray(),
      col.countDocuments(query),
    ]);

    const serialized = bots.map((b) => ({
      ...b,
      _id: b._id.toString(),
    }));

    const data = {
      bots: serialized,
      total,
      page,
      totalPages: Math.ceil(total / limit),
    };
    cache[cacheKey] = { data, ts: Date.now() };
    return NextResponse.json(data);
  } catch (e) {
    console.error("Bots API error:", e);
    return NextResponse.json({ error: "Database error" }, { status: 500 });
  }
}
```

**Step 2: Test the API route**

```bash
cd ~/acme/trading-ai/apps/dashboard
# Ensure .env has MONGO_URI set, then:
curl -s "http://localhost:3000/api/hyperliquid/bots" -H "Authorization: Bearer $DASHBOARD_PASSWORD" | python3 -m json.tool
```

**Step 3: Commit**

```bash
git add dashboard/app/api/hyperliquid/bots/
git commit -m "feat: add dashboard API route for ZEC bots"
```

---

### Task 6: Dashboard UI — ZEC Bots Tab

**Files:**
- Modify: `dashboard/app/hyperliquid/page.js`

**Step 1: Add "ZEC Bots" tab and table to the Hyperliquid page**

In `dashboard/app/hyperliquid/page.js`:

1. Add a third tab `{ key: "bots", label: "ZEC Bots" }` to the tab bar (line ~171)
2. Add state for bots data: `const [bots, setBots] = useState([])`
3. In `fetchData`, when `view === "bots"`, fetch from `/api/hyperliquid/bots`
4. Add the bots table rendering with columns: Wallet, Bot Score, Trades/Day, Win Rate, Total PnL, Avg Size, Pattern, Last Active

The bots table should follow the exact same styling as the existing signals table (same hover states, color coding, font classes).

**Key column rendering:**
- **Wallet**: `{b.wallet.slice(0, 6)}...{b.wallet.slice(-4)}` in `text-amber-300 font-mono`
- **Bot Score**: color-coded — `text-emerald-400` if >=70, `text-amber-400` if >=40
- **Win Rate**: `{(b.win_rate * 100).toFixed(1)}%`
- **Total PnL**: green if positive, red if negative, formatted with `$`
- **Pattern**: badge using existing `SignalBadge` component with pattern_type
- **Last Active**: use existing `formatTime(new Date(b.last_seen).getTime())`

**Step 2: Test in browser**

Navigate to the Hyperliquid page, click "ZEC Bots" tab, verify table renders with data from MongoDB.

**Step 3: Commit**

```bash
git add dashboard/app/hyperliquid/page.js
git commit -m "feat: add ZEC Bots tab to Hyperliquid dashboard page"
```

---

### Task 7: Final Integration Test & Polish

**Step 1: Run the scanner to populate data**

```bash
cd ~/acme/trading-ai
python -m hl_bot_scanner.scanner
```

**Step 2: Verify dashboard shows the data**

Open the dashboard, navigate to Hyperliquid page, click "ZEC Bots" tab. Verify:
- Table shows bot entries from MongoDB
- Sorting works (click column headers)
- Bot scores are color-coded correctly
- Wallet addresses are truncated

**Step 3: Final commit**

```bash
git add -A
git commit -m "feat: complete Hyperliquid ZEC bot scanner with dashboard integration"
```
