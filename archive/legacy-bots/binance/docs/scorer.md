# Scorer — Signal Accuracy Measurement

`scorer.py` reads bot log files, fetches follow-up price data, and scores whether each signal was correct.

## CLI Reference

```bash
python scorer.py [options]
```

| Argument | Default | Description |
|----------|---------|-------------|
| `--log-dir` | `logs/` | Directory containing bot log files |
| `--output` | `results/` | Output directory for reports |
| `--lookahead` | `10` | Number of candles to look ahead |
| `--coins` | all | Filter to specific coins |

### Examples

```bash
# Score all signals with default lookahead
python scorer.py

# Custom lookahead, specific coins
python scorer.py --lookahead 5 --coins BTC ETH

# Different directories
python scorer.py --log-dir /var/log/signals/ --output /tmp/results/
```

## Scoring Methodology

For each logged signal (NEUTRAL signals are skipped):

1. **Parse** the log entry to get coin, timeframe, signal direction, strength, close price, timestamp
2. **Fetch** current price data for that coin/timeframe from Hyperliquid
3. **Find** the candle matching the signal timestamp
4. **Look ahead** N candles from the signal candle
5. **Compute** price change: `(close_after - close_at_signal) / close_at_signal * 100`

### Hit/Miss Logic

| Signal | Price Change | Result |
|--------|-------------|--------|
| LONG | positive | HIT |
| LONG | negative | MISS |
| SHORT | negative | HIT |
| SHORT | positive | MISS |

### MFE and MAE

Within the lookahead window:

- **MFE (Max Favorable Excursion):** Best the trade could have done
  - LONG: `(highest_high - entry) / entry * 100`
  - SHORT: `(entry - lowest_low) / entry * 100`

- **MAE (Max Adverse Excursion):** Worst drawdown before outcome
  - LONG: `(lowest_low - entry) / entry * 100` (negative = drawdown)
  - SHORT: `(entry - highest_high) / entry * 100` (negative = drawdown)

MFE and MAE use high/low prices (not just close) for accuracy.

## Output Format

### Summary Report — `results/accuracy_{date}.txt`

Contains breakdowns by:
- Overall accuracy (hits / total)
- Direction (LONG / SHORT) with average gain/loss
- Regime (TRENDING / RANGING)
- Timeframe
- Strength bucket (weak 1-30, moderate 31-60, strong 61-100)
- Top 5 performers and worst 5 signals

### Detail File — `results/signals_{coin}_{date}.txt`

Per-signal table:
```
time                 | tf  | signal | str | close   | after   | change% | MFE%  | MAE%  | hit
2026-02-08 14:00 UTC | 1h  | LONG   | 65  | 42150.0 | 42580.0 |  +1.02% | +1.5% | -0.3% | YES
```

## Interpretation Guide

- **Overall accuracy > 55%** is meaningful for crypto signals
- **Strength correlation:** higher strength signals should have higher accuracy. If weak signals (1-30) outperform strong (61-100), the strength model needs recalibration
- **Regime accuracy:** trending signals should generally outperform ranging
- **MFE vs MAE:** high MFE with low MAE = clean signals. High MAE = signals that go against you before working

## Caveats

- **Lookahead bias:** scoring uses N candles after signal, but a live trader doesn't know the future. Results show signal quality, not realizable PnL
- **Slippage not modeled:** real fills won't match the logged close price exactly
- **API availability:** if Hyperliquid can't return data for the signal's time window, that signal is skipped
- **Deduplication:** bot only logs signal changes, so consecutive identical signals aren't scored (by design)
