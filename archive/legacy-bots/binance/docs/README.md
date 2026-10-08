# Binance Signal Generator

Multi-regime adaptive signal generator with paper trading for Binance spot/futures.

## Architecture

```
Binance API (klines)
      │
      ▼
  indicators (ADX, EMA, MACD, Supertrend, BB, RSI, ATR)
      │
      ▼
  regime detection (ADX threshold → TRENDING / RANGING)
      │
      ▼
  signal evaluation (trending: EMA cross + confirmations)
      │                (short TF: volatility window detection)
      │
      ▼
  market context (Fear & Greed, Funding Rate, L/S Ratio, Open Interest)
      │            → contrarian strength adjustment (±15 max)
      │
      ▼
  unified_bot.py (multi-pair scanner + paper trading engine)
      │
      ├─► console output (signal + market context + P&L)
      ├─► Slack notifications (Block Kit formatted)
      └─► MongoDB (signals, tracker_signals, positions, engine state)
```

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run the unified bot (all configured pairs)
python unified_bot.py

# Or via run_server.sh
./run_server.sh run         # start unified bot (background)
./run_server.sh status      # check status
./run_server.sh logs        # tail logs
./run_server.sh stop        # stop

# Run backtest
python main_backtest.py ETH --timeframe 4h

# Optimize parameters
python optimize.py ETH --timeframe 4h
python optimize_short_tf.py ZEC --timeframe 15m
```

## File Map

| File | Purpose |
|------|---------|
| `unified_bot.py` | Multi-pair scanner + paper trading (main entry point) |
| `bot.py` | Legacy single-pair signal analyzer |
| `paper_trader.py` | Legacy standalone paper trading engine |
| `run_server.sh` | Server runner — run/start/stop/status/logs |
| `optimize.py` | Long TF parameter grid search |
| `optimize_short_tf.py` | Short TF volatility window param optimizer |
| `stats.py` | Analytics commands for paper trading results |
| `db.py` | MongoDB: signals (trades), tracker_signals (all scanner output), positions, engine state |
| `adaptive_strategy/` | Core strategy: config, indicators, signals, regime, backtest |
| `market_data/` | External market indicators: Fear & Greed, Funding, L/S, OI |
| `notifications/` | Slack webhook notifications (Block Kit) |
| `paper_trading/` | Paper trading engine with MongoDB state persistence |
| `docs/` | Documentation |

## Strategy

### Long Timeframes (1h, 4h, 1d) — Trending Only

EMA8/21 cross + 2/3 confirmations (MACD, EMA55, Supertrend). Ranging regime returns NEUTRAL (disabled — 0% historical win rate).

### Short Timeframes (1m, 5m, 15m) — Volatility Window

ATR expansion + volume surge + directional candle + EMA alignment. Higher TF trend confirmation (5m→1h, 15m→4h). Does not require trending regime.

### Market Context (External Indicators)

Contrarian strength modifiers applied to all signals:

| Indicator | Source | Effect |
|-----------|--------|--------|
| Fear & Greed | alternative.me | Extreme Fear boosts LONG (+10), Extreme Greed boosts SHORT (+10) |
| Funding Rate | Binance Futures | Positive rate boosts SHORT (longs overleveraged), negative boosts LONG |
| Long/Short Ratio | Binance Futures | Crowd long (>2.0) boosts SHORT, crowd short (<0.5) boosts LONG |
| Open Interest | Binance Futures | Display only — context for conviction assessment |

Net adjustment capped at ±15 to prevent overwhelming technical signals.

### Per-Coin Configuration

Parameters optimized per coin via grid search (ATR multiplier, ADX threshold, vol window settings). See `COIN_PARAMS` in `adaptive_strategy/config.py`.

## Active Paper Trading Pairs

BTC, ETH, SOL, ZEC × 5m, 15m, 1h, 4h (XAU/XAG removed — Futures-only on Binance Spot).

## Dashboard

- **Signals** tab: All LONG/SHORT from scanner (same as Slack) — `tracker_signals` collection
- **Trades** tab: Opened/closed paper trades — `signals` collection, with PnL and Peak PnL columns
