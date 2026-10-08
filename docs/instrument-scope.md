# Instrument scope and data sources

## ZEC

- Product: Binance USDⓈ-M Futures `ZECUSDT`.
- Scanner: `bots/gold-zec/data/binance_futures.py`; open candles are removed before strategy evaluation.
- Dashboard: `/binance/zec`; the chart, live ticker, and AI analysis use Binance Futures market endpoints.
- Scanner setup signals come from `binance-signals`. The separate `signals` collection currently has zero ZEC records; the legacy `insert_signal()` helper is not called by the active scanner, so there is no scanner trade simulation log yet. Manual practice entries live separately in `trading-journal`.

## Gold

- Dashboard route: `/gold`, using the Yahoo Finance `GC=F` research feed through `app/api/gold/klines`.
- Scanner source: Yahoo Finance continuous futures ticker `GC=F`, from `bots/gold-zec/data/gold.py`; it is a research proxy, not the user's eventual broker CFD.
- Dashboard candles, displayed price, AI context, and strategy signals use the same `GC=F` proxy/source label. On a direct Yahoo chart-feed timeout, completed 5m/15m/1h/4h candles can fall back to the scanner's bounded Mongo cache, clearly labeled as cached. Setup signals and cached candles stay in the isolated `gold-gc-signals` database. Its separate `signals` collection currently has zero Gold records; the legacy `insert_signal()` helper is not called by the active scanner, so there is no scanner trade simulation log yet. Manual practice entries live separately in `trading-journal`.
- `GC=F` is a COMEX continuous futures proxy; it does not match a retail XAUUSD CFD's prices, spread, swaps, or execution. The TradingView broker account will be connected later. Confirm its symbol and data feed before applying these Gold signals to that account.

## Strategy separation

The scanner dispatches to separate hypotheses in `strategy/zec.py` and `strategy/gold.py`, with shared indicator calculations and signal formatting. ZEC uses short-timeframe volatility/volume breakouts, higher-timeframe trend continuation, and low-ADX range reversals. Gold uses liquid-session EMA trend pullbacks and currently disables 5m signals. Both are unvalidated; no performance claim is supported until product-matched historical data, execution costs, and out-of-sample evaluation are in place. Keep research and reporting separate by instrument and product.

TradingView has separate indicator studies in `tradingview/zec/` and `tradingview/gold/`. They expose chart markers and alert conditions only. Gold's script still requires a feed check because the Python research source is Yahoo `GC=F`, not the later Vantage CFD.

## Active scope

Keep the two instrument pages, their relevant data/API code, shared charting and analytics, and the `gold-zec` scanner. Other market prototypes are retained under `archive/` for recovery, but are outside the active product scope.
