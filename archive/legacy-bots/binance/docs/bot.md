# Bot — 24/7 Signal Monitor

`bot.py` continuously scans coins on Hyperliquid and logs signal changes.

## CLI Reference

```bash
python bot.py <coins...> [options]
```

| Argument | Default | Description |
|----------|---------|-------------|
| `coins` | (required) | One or more coin symbols: `BTC ETH SOL` |
| `--interval` | `1` | Scan interval in minutes |
| `--timeframes` | all 7 | Timeframes to monitor: `1m 5m 15m 30m 1h 4h 1d` |
| `--log-dir` | `logs/` | Directory for log files |

### Examples

```bash
# Monitor BTC and ETH every minute, all timeframes
python bot.py BTC ETH

# Monitor ZEC every 5 minutes, only 1h and 4h
python bot.py ZEC --interval 5 --timeframes 1h 4h

# Custom log directory
python bot.py BTC ETH SOL --log-dir /var/log/signals/
```

## Signal Deduplication

The bot only logs when a signal **changes**:
- Direction change: LONG -> SHORT, NEUTRAL -> LONG, etc.
- Strength shift: >= 10 points from last logged strength (same direction)
- First scan always logs (no previous signal)

This prevents flooding logs with identical repeated signals.

## Log Format

Log files: `logs/{COIN}_{YYYY-MM-DD}.log`

Each line:
```
YYYY-MM-DD HH:MM:SS coin=BTC | tf=1h | signal=LONG | strength=65 | regime=TRENDING | adx=28.5 | close=42150.0 | stop_loss=41500.0 | reason=EMA8(421)>EMA21(415), MACD bullish | rsi=45.0 | ema_8=421.0
```

Fields (pipe-delimited, key=value):
- `coin` — symbol
- `tf` — timeframe
- `signal` — LONG / SHORT / NEUTRAL
- `strength` — 0-100
- `regime` — TRENDING / RANGING
- `adx` — ADX value (or N/A)
- `close` — price at signal time
- `stop_loss` — calculated stop loss (or N/A)
- `reason` — human-readable signal reason
- Additional indicator fields (rsi, ema_8, ema_21, etc.)

## Running on a Server

Use `run_server.sh` for background operation:

```bash
./run_server.sh start BTC ETH --interval 5
./run_server.sh status
./run_server.sh stop
```

See `./run_server.sh --help` for all commands.
