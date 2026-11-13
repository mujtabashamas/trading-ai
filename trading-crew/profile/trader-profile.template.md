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

## Daily limits
- Maximum trades a day: <n>
- Stop the day at +<dollars>
- Stop the day at -<dollars>

## Limits Marshal uses
List each value here once; Marshal passes them to `tools/risk-check.py`: trades a day, stop at profit, stop at loss, losses in a row that stop the day, cool-down minutes after a loss, risk per trade, lot cap, dollars per point per lot, smallest lot and step, and your timezone offset from UTC.

## Position sizing for your instrument
- Dollar value of one point per lot: <value>. Lot = dollars at risk / (stop in points x value per point).

## Hard rules
- The agents never place, modify or close a trade. You decide and you click.
- Alerts go on the correct side of price.
- Lines are straight, joined point to point, drawn on exact candle times, and must not cross candles.
