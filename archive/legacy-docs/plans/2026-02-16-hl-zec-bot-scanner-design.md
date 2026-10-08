# Hyperliquid ZEC Bot Scanner — Design

**Date:** 2026-02-16
**Status:** Approved

> Location note: this design predates the workspace reorganization. Its scanner is now under `bots/hyperliquid/hl_bot_scanner/`, and dashboard paths are under `apps/dashboard/`.

## Goal

Find profitable trading bots on Hyperliquid's ZEC market by analyzing on-chain trade data. Save results to MongoDB and display on the existing dashboard.

## Approach

**Two-phase API approach:**
1. **Discovery:** Use HL explorer API to scan recent blocks for ZEC trades, extracting wallet addresses from `side_info` fields (each trade has buyer + seller addresses)
2. **Analysis:** For each discovered wallet, use `userFillsByTime` to get their full ZEC trade history, then score for bot-like behavior

**Why not `recentTrades`?** It doesn't include wallet addresses — only price/size/side.

**Data source:** Hyperliquid's L1 node_trades format includes `side_info: [{user: "0x...", ...}, {user: "0x...", ...}]` for every trade. We access this via the explorer API (`POST https://api.hyperliquid.xyz/explorer` with `type: "block_details"`).

## Components

### 1. Python Scanner Script (`hl_bot_scanner/scanner.py`)

Manual CLI script. Run it, it scans, saves, exits.

**Flow:**
1. Scan recent HL explorer blocks for ZEC trades → collect unique wallet addresses
2. For each wallet, call `userFillsByTime` to get their ZEC fill history
3. Score each wallet on:
   - **Frequency** (30%): trades per day — bot threshold 5+/day
   - **Win rate** (30%): % profitable trades — threshold >60%
   - **Pattern regularity** (40%): fixed intervals, consistent sizing
4. Wallets scoring above threshold → save to MongoDB
5. Print summary table to terminal

**Scoring:**
```
bot_score = (frequency_score * 0.3) + (win_rate_score * 0.3) + (pattern_score * 0.4)
```

Each sub-score is 0–100. Wallets with `bot_score >= 40` are saved.

**Usage:** `python hl_bot_scanner/scanner.py`

### 2. MongoDB Schema

**Database:** `hl-signals` (existing)
**Collection:** `zec_bots`

```json
{
  "wallet": "0xabc...",
  "bot_score": 85,
  "total_trades": 342,
  "trades_per_day": 12.4,
  "win_rate": 0.73,
  "total_pnl": 4520.50,
  "avg_trade_size": 150.0,
  "pattern_type": "fixed_interval",
  "avg_interval_min": 15,
  "size_consistency": 0.92,
  "first_seen": "2026-01-15T...",
  "last_seen": "2026-02-16T...",
  "last_scanned": "2026-02-16T...",
  "sample_trades": []
}
```

Upsert on `wallet` — re-running the scanner updates existing entries.

### 3. Dashboard API Route (`dashboard/app/api/hyperliquid/bots/route.js`)

- Queries `hl-signals.zec_bots` collection
- Same auth/pagination/caching pattern as existing signals route
- Supports sorting by `bot_score`, `total_pnl`, `win_rate`, `trades_per_day`

### 4. Dashboard UI (modify `dashboard/app/hyperliquid/page.js`)

Add third tab: **"Signals" | "Trades" | "ZEC Bots"**

Table columns:
| Wallet | Bot Score | Trades/Day | Win Rate | Total PnL | Avg Size | Pattern | Last Active |

- Wallet: truncated `0xabc...def`
- Bot Score: color-coded (green >70, amber >40)
- Win Rate: percentage
- Total PnL: green/red
- Pattern: badge ("Fixed Interval", "Size Pattern", "High Freq")

## Dependencies

- `requests` (Python, for HL API calls)
- `pymongo` (Python, already in project)
- Existing dashboard MongoDB connection

## Not in Scope

- Automated/scheduled runs (manual only for now)
- Copy-trading
- S3 archive deep scan (future enhancement)
- Markets other than ZEC
