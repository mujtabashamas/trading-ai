# Trader profile (SAMPLE, fictional)

This is an invented profile used for the examples and tests in this package. Copy `trader-profile.template.md` to `trader-profile.md` and fill in your own.

## Account and instrument
- Broker and account shown in TradingView: Example Broker, account 00000000 (fictional).
- Instrument: XAUUSD (gold). One symbol only.
- Layout name in TradingView: My Gold Chart
- Timezone: UTC+0

## Style
- Entry timeframe: M15. Higher timeframes give direction only.
- Entry trigger: M15 candle close, not a touch.
- Risk per trade: about $20, stops of 8 to 10 points.

## Daily plan
- Up to 5 trades a day. Stop the day at +$200. Stop the day at -$100.

## Limits Marshal uses (the one place these numbers live)
| Limit | Value | Where it came from |
|---|---|---|
| Trades a day (`--max-trades`) | 5 | Set by the trader |
| Stop the day at profit (`--stop-win`) | 200 | Set by the trader |
| Stop the day at loss (`--stop-loss`) | 100 | Set by the trader |
| Losses in a row that stop the day (`--max-consecutive`) | 2 | Set by the trader |
| Cool-down after a loss in minutes (`--cooldown-min`) | 15 | Set by the trader |
| Risk per trade in dollars (`--risk-per-trade`) | 20 | Set by the trader |
| Lot cap (`--max-lot`) | 0.10 | Set by the trader |
| Dollars per point per 1.0 lot (`--point-value`) | 100 (gold) | Broker contract |
| Smallest lot and step (`--min-lot`, `--lot-step`) | 0.01, 0.01 | Broker |
| Trader's day (`--tz-offset`) | 0 | Trader's timezone |

## Position sizing for gold
- 1 lot = $100 per point. Lot = dollars at risk / (stop in points x 100).

## Hard rules
- The agents never place, modify or close a trade. The trader decides and clicks.
- Alerts go on the correct side of price.
- Lines are straight, joined point to point, drawn on exact candle times, and must not cross candles.
