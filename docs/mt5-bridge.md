# Vantage MT5 read-only quote bridge

The Gold chart, technical panel, and AI candle context use broker XAUUSD CFD candles and quotes from the Vantage MT5 terminal. The ZEC broker chart uses Vantage ZECUSD, while its separate research pipeline remains on Binance Futures. Gold scanner records remain Yahoo GC=F proxy research and are kept separate from XAUUSD levels.

## Connect MT5

1. Keep the local dashboard running at `http://127.0.0.1:3000`.
2. In MT5, open **Tools → Options → Expert Advisors** and add `http://127.0.0.1:3000` to allowed WebRequest URLs.
3. Download the compiled `AcmeQuoteBridge.ex5` from the instrument page's MT5 market feed card and copy it to `MQL5/Experts`. The `.mq5` source is there too if you want to compile it in MetaEditor with **F7**.
4. In MT5, open the Vantage **XAUUSD** or **ZECUSD** chart and attach `AcmeQuoteBridge`.
5. On the same instrument page, copy the local bridge token and paste it into the EA's `BridgeToken` input.

The EA only reads `XAUUSD` or `ZECUSD` quotes and candles and posts them to the local dashboard. It contains no order submission, modification, or close calls. A WebRequest call is synchronous; the EA sends one small localhost request per second. On startup it backfills native M5, M15, H1, H4, and D1 broker candles; M1 updates continue afterward. One-, five-, and fifteen-second bars are aggregated from received ticks while the EA is active and cannot be backfilled. Vantage demo server time is converted with the EA's `ServerUtcOffsetHours` input, currently `3`; change that input if the broker changes its server clock.

Bridge data is stored locally in `apps/dashboard/.data/` as separate instrument and timeframe files and is ignored by Git. Full startup snapshots replace the matching timeframe cache, preventing duplicated bars when an offset or terminal setting changes. The random pairing token is stored in `apps/dashboard/.env.local` and must not be committed or shared. If that token changes, reattach the EA with the new token.

## Demo execution agents

`AcmeDemoBot.ex5` is a separate EA from the read-only quote bridge. Attach it only to a Vantage demo XAUUSD or ZECUSD M15 chart and set its token from **Bot Desk**. The EA checks that MT5 reports a demo account on a server name containing `demo`, and starts paused. Enabling requires a fresh demo heartbeat, then a separate confirmation in Bot Desk; the API rejects enable requests with a missing, stale, or non-demo heartbeat and disarms a bot whose heartbeat goes stale. After a disconnect, require a new heartbeat and explicit re-enable. When enabled, the EA may send demo market orders on a new M15 signal. It attaches an SL and TP and enforces 0.25% risk per trade, a 1% daily loss stop, at most three bot entries per day, and one open position per instrument. The limits do not establish profitability or eliminate execution risk. Keep it paused unless you are deliberately observing demo orders. Never attach this demo EA to a live account.

The MQL5 EA rules are **not** the Python scanner rules or the longer backtests shown under Strategy Research. Gold uses an M15 EMA21/55 pullback with RSI confirmation, without a London/New York session filter. ZEC uses an M15 20-bar break with ADX and EMA8/21/55 confirmation, without the scanner's higher-timeframe or volume filters. `bots/gold-zec/mt5_demo_backtest.py` reproduces these EA entries against the locally cached Vantage M15 bars as a short smoke test. Its zero-cost, short-window results do not validate either agent; the Bot Desk displays the current holdout snapshot for context.

The Bot Desk reports account mode, the last completed M15 setup state, positions, trade counts, P&L, and event messages only after each EA has attached and sent a heartbeat. A green dashboard card or a cached candle is not evidence that the agent is currently connected. A demo agent can attempt an order only once when a new M15 candle begins; retaining the setup label on the dashboard does not cause repeated attempts.

Paper journaling uses the MT5 quote for Gold, but its simple `price units` sizing is not broker lots. It does not compute P&L using the MT5 contract size, margin, spread costs, commissions, swaps, or slippage. Scanner signals in Gold remain GC=F proxy values and must not be treated as XAUUSD entries.
