# Hyperliquid Signal Generator

Multi-regime adaptive signal generator for Hyperliquid perpetuals.

## Architecture

```
fetch_klines (Hyperliquid API)
      │
      ▼
  indicators (ADX, EMA, MACD, Supertrend, BB, RSI, ATR)
      │
      ▼
  regime detection (ADX threshold → TRENDING / RANGING)
      │
      ▼
  signal evaluation (trending: EMA/MACD/Supertrend, ranging: BB/RSI)
      │
      ▼
  bot.py (24/7 loop, dedup, file logging)
      │
      ▼
  scorer.py (accuracy scoring from logs)
```

## Quick Start

```bash
# Run commands from this bot's directory
cd ~/acme/trading-ai/bots/hyperliquid

# Install dependencies
pip install -r requirements.txt

# One-shot signal check
python main_adaptive.py BTC --timeframes 1h 4h

# Run the 24/7 bot
python bot.py BTC ETH SOL --interval 1 --log-dir logs/

# Run on a server (background)
./run_server.sh start BTC ETH --interval 5
./run_server.sh status
./run_server.sh score --lookahead 10
./run_server.sh stop

# Score past signals
python scorer.py --log-dir logs/ --output results/ --lookahead 10

# Run backtest
python main_backtest.py BTC --timeframe 1h

# Run tests
pytest tests/
```

## File Map

| File | Purpose |
|------|---------|
| `bot.py` | 24/7 signal bot with console + file logging |
| `scorer.py` | Signal accuracy scorer — reads logs, scores vs actual price |
| `run_server.sh` | Server runner — start/stop/status/score |
| `main_adaptive.py` | One-shot adaptive signal display |
| `main_backtest.py` | Backtest runner |
| `main.py` | Legacy single-coin analyzer |
| `adaptive_strategy/` | Adaptive strategy: config, indicators, signals, regime, backtest |
| `hl_data/` | Hyperliquid data: fetcher, config, indicators, signals, display |
| `tests/` | pytest test suite |
| `docs/` | Documentation |

## Strategy

Two regimes detected by ADX (threshold: 25):

**Trending (ADX >= 25):** EMA8/21 cross + confirmations (MACD, EMA55 alignment, Supertrend direction). Strength from EMA gap + confirmation tier + volume.

**Ranging (ADX < 25):** Bollinger Band touches + RSI extremes. LONG at lower band + oversold, SHORT at upper band + overbought.

Stop loss: ATR(21) x 2.5 from entry.

## Further Docs

- [Bot usage and log format](bot.md)
- [Scorer methodology](scorer.md)
