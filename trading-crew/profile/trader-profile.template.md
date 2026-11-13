# Trader profile (template)

Copy this file to `trader-profile.md` and fill it in. Every agent reads `trader-profile.md` first. It stays on your machine.

## Account and instrument
- Broker and account shown in TradingView: <broker, account>. Do not paste passwords or keys.
- Instrument: <XAUUSD or your symbol>. One symbol until you say otherwise.
- Layout name in TradingView: <your layout name>
- Timezone: <for example UTC+5>

## Style
- Entry timeframe: <for example M15>. Higher timeframes give direction only.
- Entry trigger: <for example candle close, not a touch>
- Risk per trade: <dollars or percent of the account>

## Limits Marshal uses (the one place these numbers live)
Marshal passes every value in this table to `tools/risk-check.py` as the flag shown. Put plain numbers in the Value column. Replace the values with your own; the ones marked "proposed default" are on until you change them.

| Limit | Flag | Value | Note |
|---|---|---|---|
| Trades a day | `--max-trades` | 5 | Your choice |
| Stop the day at this profit (USD) | `--stop-win` | 200 | Your choice |
| Stop the day at this loss (USD, a positive number) | `--stop-loss` | 100 | Your choice |
| Losses in a row that stop the day | `--max-consecutive` | 2 | Proposed default: on until you change it |
| Cool-down after a loss (minutes) | `--cooldown-min` | 15 | Proposed default: on until you change it |
| Risk per trade (USD) | `--risk-per-trade` | 20 | Your choice |
| Lot cap | `--max-lot` | 0.10 | Proposed default: on until you change it |
| Smallest lot your broker allows | `--min-lot` | 0.01 | Broker |
| Lot step | `--lot-step` | 0.01 | Broker |
| USD per point per 1.0 lot | `--point-value` | 100 | Instrument (100 for gold) |
| Hours to add to UTC for your local time | `--tz-offset` | 0 | UTC+5 is 5, UTC-5 is -5, India is 5.5 |

Journal times are UTC. The tz offset only decides where your trading day starts and ends.

## Position sizing for your instrument
- Dollar value of one point per lot: <value>. Lot = dollars at risk / (stop in points x value per point).

## Hard rules
- The agents never place, modify or close a trade. You decide and you click.
- Alerts go on the correct side of price.
- Lines are straight, joined point to point, drawn on exact candle times, and must not cross candles.
