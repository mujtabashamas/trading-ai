# Multi-Timeframe Trading Bot

ONE bot per coin that analyzes **ALL timeframes** (15m, 1h, 4h) for signal confluence and executes paper trades when timeframes align.

## 🎯 Strategy

### Multi-Timeframe Confluence

Instead of running separate bots per timeframe, each bot:
- **Fetches** data from 15m, 1h, and 4h simultaneously
- **Analyzes** signals across all timeframes
- **Trades** only when timeframes align in the same direction

```
Example: BTC Bot
├── 4h: BULLISH (Primary trend)
├── 1h: BULLISH (Intermediate confirmation)
└── 15m: LONG (Entry timing)
    → ✓ ALL ALIGNED → OPEN LONG TRADE
```

### Why Multi-Timeframe?

**❌ Old Approach (Per-Timeframe Bots):**
- 9 separate bots (BTC_15m, BTC_1h, BTC_4h, ETH_15m, etc.)
- Each bot looks at only ONE timeframe
- Generates conflicting signals
- No cross-timeframe analysis

**✅ New Approach (Multi-Timeframe per Coin):**
- 3 bots total (BTC, ETH, SOL)
- Each bot analyzes ALL timeframes together
- Trades only on confluence
- Higher quality signals

## 🚀 Quick Start

### Start All Bots

```bash
cd ~/acme/trading-ai/bots/binance
./run_server.sh
```

This launches:
- **BTC bot** (15m + 1h + 4h analysis)
- **ETH bot** (15m + 1h + 4h analysis)
- **SOL bot** (15m + 1h + 4h analysis)

### Stop All Bots

```bash
./run_server.sh --stop
```

### Reset & Fresh Start

```bash
./run_server.sh --reset
```

## 📊 Monitoring

### View Logs

```bash
# BTC bot
tail -f logs/bot_BTC.log

# ETH bot
tail -f logs/bot_ETH.log

# SOL bot
tail -f logs/bot_SOL.log

# All bots
tail -f logs/bot_*.log
```

### Check Status

```bash
ps aux | grep bot.py
```

## 📁 File Structure

```
trading-ai/bots/binance/
├── bot.py                    # Multi-timeframe trading bot
├── run_server.sh             # Launch all bots
├── adaptive_strategy/
│   ├── signals.py            # Multi-timeframe signal logic
│   ├── config.py
│   └── indicators.py
├── paper_trading/
│   └── engine.py             # Paper trading engine
└── logs/
    ├── bot_BTC.log           # BTC bot logs
    ├── bot_ETH.log           # ETH bot logs
    ├── bot_SOL.log           # SOL bot logs
    ├── state_BTC.json        # BTC bot state
    ├── state_ETH.json        # ETH bot state
    └── state_SOL.json        # SOL bot state
```

## ⚙️ Configuration

Edit `run_server.sh`:

```bash
# Coins to trade
COINS=("BTC" "ETH" "SOL")

# Capital per coin
CAPITAL=10000

# Scan interval (minutes)
INTERVAL=5
```

## 🎛️ Manual Usage

Run individual bot:

```bash
# BTC bot
python3 bot.py BTC --interval 5 --capital 10000

# ETH bot with custom settings
python3 bot.py ETH --interval 10 --capital 5000

# SOL bot with reset
python3 bot.py SOL --reset
```

## 📈 Signal Logic

### Confluence Rules

| 15m      | 1h       | 4h       | Result                    |
|----------|----------|----------|---------------------------|
| LONG     | LONG     | LONG     | ✅ **STRONG LONG** (100%) |
| SHORT    | SHORT    | SHORT    | ✅ **STRONG SHORT** (100%)|
| LONG     | LONG     | NEUTRAL  | ⚠️ **WEAK LONG** (70%)    |
| SHORT    | SHORT    | NEUTRAL  | ⚠️ **WEAK SHORT** (70%)   |
| LONG     | SHORT    | LONG     | ❌ **NO TRADE** (conflict)|
| NEUTRAL  | NEUTRAL  | NEUTRAL  | ❌ **NO TRADE** (no setup)|

### Timeframe Roles

- **4h:** Primary trend direction (must align)
- **1h:** Intermediate trend confirmation
- **15m:** Entry timing and precision

## 💰 Performance Tracking

Each bot tracks:
- ✅ Capital and unrealized PnL
- ✅ Trade history and statistics
- ✅ Win rate and total PnL
- ✅ Open positions with trailing stops
- ✅ State persistence (survives restarts)

## 🔧 Troubleshooting

### Bot won't start

```bash
# Check if port in use
lsof -i :8080

# Check API connectivity
curl -s https://api.binance.com/api/v3/ping
```

### Bot crashed

```bash
# Check error logs
tail -n 100 logs/bot_BTC.log | grep -i error

# Restart bot
./run_server.sh --reset
```

### High CPU usage

```bash
# Check bot processes
top -p $(pgrep -d',' -f bot.py)
```

## 📝 Example Output

```
🚀 Starting Multi-Timeframe Trading Bots
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Coins:      BTC ETH SOL
Timeframes: 15m, 1h, 4h (multi-TF confluence)
Capital:    $10,000 per coin
Interval:   5 minutes
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

▶ Starting BTC bot → logs/bot_BTC.log
  PID: 12345
▶ Starting ETH bot → logs/bot_ETH.log
  PID: 12346
▶ Starting SOL bot → logs/bot_SOL.log
  PID: 12347

✓ All bots started successfully!
```

## 🎯 Key Improvements

1. **Multi-timeframe confluence** - trades only when all timeframes align
2. **Simplified architecture** - 3 bots instead of 9
3. **Better signal quality** - no conflicting timeframe signals
4. **Unified codebase** - easier to maintain and update
5. **Clean state management** - one state file per coin

---

**Total Bots:** 3 (BTC, ETH, SOL)
**Timeframes per Bot:** 3 (15m, 1h, 4h)
**Total Capital:** $30,000 (3 × $10,000)
