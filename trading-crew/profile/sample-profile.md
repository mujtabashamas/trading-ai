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
| Hardest risk for one trade (USD), used by the lot gate | `--max-trade-risk` | 35 | A lot that risks more than this is a STOP. Set your own number |
| After a day that made this much (USD), halve the lot cap next day | `--half-after-win` | 200 | Set your own number, or 0 to switch the rule off |
| Hours to add to UTC for your local time | `--tz-offset` | 0 | UTC+5 is 5, UTC-5 is -5, India is 5.5 |

Journal times are UTC. The tz offset only decides where your trading day starts and ends.

## Money register (read by Marshal at the close of the day)
The trading account keeps a base. Profit above it is swept out each week: a share to use, the rest to your goal fund. Marshal reads `trading-crew/workspace/register.csv` with `tools/register.py status` and passes these values.

| Setting | Flag | Value | Note |
|---|---|---|---|
| Amount that stays in the trading account (USD) | `--base` | 1000 | Set your own number |
| Share of swept profit you may use (percent) | `--spend-pct` | 30 | Set your own number; the rest goes to the goal |
| Goal fund (USD) | `--goal` | 100000 | Set your own number |

Record equity, money in and money out with `python3 -I trading-crew/tools/register.py add --kind equity|deposit|spend|goal --amount <USD>`.

## Position sizing for gold
- 1 lot = $100 per point. Lot = dollars at risk / (stop in points x 100).

## Hard rules
- The agents never place, modify or close a trade. The trader decides and clicks.
- Alerts go on the correct side of price.
- Lines are straight, joined point to point, drawn on exact candle times, and must not cross candles.
