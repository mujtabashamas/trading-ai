# ZEC and Gold Trading Study Workspace

This workspace focuses on two instruments with separate pages and separate strategy work:

- **ZEC:** Binance USDⓈ-M Futures (`ZECUSDT`) for the main chart and scanner, with an optional Vantage MT5 `ZECUSD` CFD chart source.
- **Gold:** Vantage MT5 `XAUUSD` CFD for the chart, quote, technical panel, and AI candle context. The separate Python scanner and its longer research history still use Yahoo Finance `GC=F`; COMEX futures are not the same product as a retail Gold CFD.

This is a learning and analysis tool. Treat generated analysis as a hypothesis to review, not as a trade instruction. Both workspaces have separate candidate strategies, research history, and manual journals. The app itself does not submit orders from its pages. Optional MT5 Expert Advisors can submit orders only to a verified demo account when attached and explicitly enabled in Bot Desk. They start paused. Their MQL rules differ from the Python scanner/backtest rules, so scanner results do not validate the EAs; neither bot is approved for live use.

Gold chart, quote, technical panel, and AI candle context use Vantage `XAUUSD`; the separate Gold scanner still uses Yahoo `GC=F` and its levels are not matched to CFD fills. ZEC research uses Binance Futures `ZECUSDT`, while its broker chart can use Vantage `ZECUSD`. Both pages label missing or stale broker data. Manual journal sizing and P&L are learning estimates, not MT5 contract sizing or net trading results.
On-demand AI analysis combines completed market candles with the latest per-timeframe scanner snapshot for that instrument. Gold adds separately generated Bull and Bear cases plus a Judge summary, following an adversarial review pattern; these are model-generated arguments over the same data, not independent market data or validated signals. Scanner records are freshness checked against their candle close time and remain unvalidated research hypotheses. The Gold agent, broker adapter, and dashboard boundaries are in [the Gold architecture](docs/gold-agent-architecture.md); repository adoption notes and research gates are in [the implementation plan](docs/implementation-plan.md).

## Active applications

```text
apps/dashboard/     Next.js dashboard, separate ZEC and Gold pages, Bot Desk, charting and journals
bots/gold-zec/      Python signal scanner and research backtester; Binance ZEC and Yahoo GC=F Gold
tradingview/        Separate ZEC and Gold Pine Script study indicators and setup notes
docs/               Current scope and data-source notes
archive/            Reversibly retained out-of-scope prototypes and historical notes
```

## Start the dashboard

```bash
cd apps/dashboard
npm install
cp .env.example .env.local
# Set MONGO_URI, SITE_PASSWORD, OPENAI_API_KEY, and a random MT5_BRIDGE_TOKEN.
npm run dev
```

See [docs/mt5-bridge.md](docs/mt5-bridge.md) for quote bridge and separately paused demo bots. Keep the token in `.env.local`; never commit it or paste it into chat.

## Run the scanner

```bash
cd bots/gold-zec
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python bot.py --once  # one update
# python bot.py       # keep scanner running; stop with Ctrl+C
```

Local setup is in ignored `.env.local` files for the dashboard and `bots/gold-zec/.env` for the scanner. Other machines need their own `MONGO_URI`, `SITE_PASSWORD`, `OPENAI_API_KEY`, and random `MT5_BRIDGE_TOKEN`. Review [docs/instrument-scope.md](docs/instrument-scope.md) before interpreting Gold records.

## Research backtest

The offline CSV backtester uses close-of-bar signals, next-bar-open entries, fixed risk-to-stop sizing, calendar-year summaries, and a chronological holdout option. A holdout run leaves a 96-bar embargo after the training boundary so a training position cannot carry into test entries. Supply a historical CSV for one product/timeframe and an explicit round-trip cost estimate. ZEC 5m/15m runs also need a separate 1h/4h CSV to reproduce their higher-timeframe filter. Gold 4h history keeps only complete consecutive hourly blocks. Do not use proxy Gold results as broker results.

```bash
cd bots/gold-zec
python backtest.py /path/to/zec-1h.csv --coin ZEC --timeframe 1h \
  --test-ratio 0.3 --risk-per-trade-pct 1 --round-trip-cost-bps 0 \
  --output /tmp/zec-trades.csv
```

The scanner's current API pulls only a short rolling window. Download a larger research window with `python data/history.py`; Binance Futures supports paginated ZEC history, while Yahoo Finance intraday Gold history is limited (roughly 60 days for 5m/15m and two years for 1h). For ZEC 5m/15m backtests, download the aligned 1h/4h confirmation series too. Check each CSV's first and last timestamps before interpreting results. Use `--test-ratio` to reserve the final chronological portion; the configured max holding period is embargoed at the boundary.

```bash
python data/history.py --coin ZEC --timeframe 1h --start 2024-01-01 --output /tmp/zec-1h.csv
python backtest.py /tmp/zec-1h.csv --coin ZEC --timeframe 1h --round-trip-cost-bps 0
python data/history.py --coin GOLD --timeframe 15m --start 2026-07-01 --output /tmp/gold-15m.csv
python backtest.py /tmp/gold-15m.csv --coin GOLD --timeframe 15m --round-trip-cost-bps 0
```

Zero basis-point costs are only a before-cost baseline; replace with documented product fees/spread/slippage before interpreting net results. Cost sensitivity examples in any research report are scenarios, not quotes from a broker.

## Strategy status

The scanner dispatches to separate candidate rules: a regime-filtered breakout/trend/range hypothesis for ZEC and a session-aware trend-pullback hypothesis for Gold. First chronological backtests are documented, but results vary substantially by timeframe and regime; neither strategy is validated or suitable for live use. Indicators and risk-output formatting remain shared infrastructure. Gold signals use GC=F proxy data, not broker XAUUSD prices or execution results.

TradingView charting assets under `apps/dashboard/public/static/charting_library` are retained because the active instrument pages use them.
Separate chart-side research indicators and manual TradingView alert setup steps are under [tradingview/](tradingview/README.md). The Pine scripts are not TradingView-compiled or connected to broker orders.

The first chronological training/holdout research pass and its limitations are recorded in [docs/research-status.md](docs/research-status.md). The holdout outcomes do not establish a trading edge.

To repeat the predeclared 1h exit-distance sensitivity analysis, run `python sensitivity.py /path/to/data.csv --coin ZEC --timeframe 1h` or substitute `GOLD`; the CSV and JSON grids are written under `backtest-results/sensitivity/`. ZEC/GOLD use separate configurations and results. The current holdout has already been inspected during this robustness pass, so future changes require a fresh period or walk-forward validation.

To repeat the fixed-rule, rolling 1h walk-forward report, run `python walk_forward.py /path/to/data.csv --coin ZEC` or substitute `GOLD`. It uses a 365-day rolling training window, quarterly test periods, a 96-bar split embargo, and 0/5/10 bps cost scenarios. CSV and JSON results go to `backtest-results/walk-forward/`.

The next implementation stages are in [docs/implementation-plan.md](docs/implementation-plan.md). The local MT5 terminal has the quote bridge and demo bot EAs installed, but they still need to be attached to broker charts. Until fresh EA heartbeats arrive, the app marks broker feeds and agents disconnected; cached candles do not prove live connectivity.
