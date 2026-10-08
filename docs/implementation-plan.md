# ZEC and Gold helper: implementation plan

## Product direction

- Build one learning and decision-support tool with a distinct ZEC workspace and a distinct Gold workspace.
- ZEC target: Binance USDⓈ-M Futures `ZECUSDT`.
- Gold chart target: Vantage MT5 demo `XAUUSD` CFD. The exact symbol is confirmed in the terminal; contract specifications and costs still need to be recorded. Yahoo `GC=F` remains the scanner/AI research proxy and must not be presented as XAUUSD history.
- The user expects to connect a broker account through TradingView later. Treat that as a future manual workflow; it does not supply this app with broker data or order access by itself.
- Keep the dashboard itself as analysis and journal software. Separate optional MT5 EAs can send demo-only orders after account checks and explicit Bot Desk enablement; they start paused and are not a live-trading path.

## Phase 1 — Confirm the instruments and data

1. Confirm the exact ZEC contract and exact Vantage Gold symbol shown in the user's platform, including whether Gold is standard XAUUSD or XAUUSD247.
2. Record per-product tick/price precision, contract size, session hours, spread/commission, swap or funding, and any weekend/rollover rules.
3. Validate that the selected historical and live data sources track those same products closely enough for research. The custom chart library currently uses our own datafeed; TradingView's Vantage broker integration does not by itself provide this app with a Vantage data API.
4. For ZEC, retain the Binance Futures source and align timestamps to completed candles. Add funding/open-interest context only after its source and timestamp are verified.
5. The Gold chart and quote now use the local Vantage MT5 bridge, while Gold scanner/AI research remain on Yahoo `GC=F`. Keep these products separate until matched historical XAUUSD candles and product costs are available for strategy research. Keep broker credentials out of source control.

**Gate:** no Gold strategy results are reported as Vantage results until its data and costs match the selected Vantage contract.

## Phase 2 — Define genuinely different strategy hypotheses

Keep reusable infrastructure such as candle handling, indicators, risk calculations, and journaling. Give each asset its own strategy entry point, rules, configuration, and output explanation.

### ZEC candidate

- Start with a regime-filtered momentum/breakout hypothesis for a continuously traded, volatile crypto future.
- Use higher-timeframe direction, volatility-aware stops, position sizing, and a clear invalidation rule.
- Treat funding, open interest, and liquidation context as separate confirmations to evaluate, not automatic trade triggers.
- Define behavior during weekend liquidity changes, sharp gaps, and funding extremes.

### Gold candidate

- Start with a session-aware XAUUSD hypothesis, such as trend pullbacks or session breakouts; compare these variants instead of assuming one is best.
- Use Gold-specific sessions and volatility, and model the actual broker spread, commission, swap, and rollover behavior.
- Keep crypto concepts such as perpetual funding and 24/7 weekend logic out of the Gold rules.
- Add macro-event filters only when a dependable calendar source and reproducible event history are available.

**Gate:** write each hypothesis as explicit, testable entry, exit, invalidation, sizing, and no-trade rules before optimizing parameters.

## Phase 3 — Backtest and try to break each strategy

1. Validate candle completeness, timestamps, missing periods, and instrument/contract continuity.
2. Prevent look-ahead and survivorship bias; calculate signals only from information available at the decision time.
3. Model spread, commissions, slippage, swaps/funding, and realistic order execution for each product.
4. Use chronological train/validation/test periods and walk-forward evaluation. Do not tune on the final holdout.
5. Test neighboring parameter values, different volatility/session regimes, and adverse cost assumptions.
6. Compare against simple baselines and report drawdown, expectancy, exposure, trade count, and performance by regime—not only win rate or net profit.
7. Keep ZEC and Gold performance separate; do not combine their results to make a weak strategy appear successful.

Use the installed Backtest Expert skill for review of the methodology. Treat its output as analysis support, not as an automatic approval to deploy.

**Gate:** a strategy advances only if results are stable out of sample and remain useful after costs; otherwise revise or reject the hypothesis.

## Phase 4 — Build the separate workspaces

- Use separate instrument workspaces: ZEC remains at `/binance/zec` and Gold now has its own `/gold` route; venue changes should not merge the pages or strategies.
- ZEC page: Futures price/candles, ZEC strategy state, funding/open-interest context when verified, levels, risk, and its own signal/journal history.
- Gold page: Vantage XAUUSD chart/quote, bridge health/setup, Gold strategy research, and its own signal/journal history. The Yahoo GC=F scanner remains explicitly separated from the CFD chart until data and cost matching is complete.
- Keep the existing TradingView chart library as the visualization layer, with a product-matched datafeed per page.
- Label every price and analysis with product, venue/source, and last update time. Show stale or missing data clearly.
- Keep analytics separated by instrument and product, with links back to each page.

## Phase 5 — Learn with paper execution and journaling

1. Run both strategies in paper mode using the same risk and cost assumptions as the backtest.
2. Store each setup's timestamped inputs, strategy version, setup type, plan adherence, rationale, entry/stop/target, exit reason, lesson, and later outcome.
3. Review R-based expectancy by instrument/setup and followed-plan status; assess missed trades, invalidated setups, execution differences, and rule violations on a fixed schedule.
4. Change one strategy rule at a time and preserve prior versions so results remain comparable.
5. Add Pine Script indicators or alerts only when useful; review with Pine Script Agent Kit and manually verify behavior in TradingView. Keep alerts distinct from broker orders.

An optional `AcmeDemoBot` EA runs separate Gold and ZEC rules in MT5. It starts paused, checks demo-account mode, and uses independent risk limits. Attaching an EA is not evidence of strategy quality; review its code, product contract settings, fills, and demo journal before any use. It must not be attached to a live account.

## Selected open-source patterns

- The Gold-only component boundaries, trust rules, data contracts, and build sequence are in [gold-agent-architecture.md](gold-agent-architecture.md).
- **Orallexa:** Gold's on-demand AI review now uses separately prompted Bull and Bear analysts followed by a Judge. The UI shows each case and the disagreement alongside the data source and the existing non-execution language. This is a debate aid, not an independent signal ensemble or evidence of predictive skill. The repository's broader stock/prediction-market models and Alpaca execution path are not part of this Gold app.
- **Vibe-Trading:** keep using this app's instrument-specific backtests, cost sensitivity, holdout and walk-forward evidence as the research workflow. Evaluate Vibe's MT5 connector later against a Vantage demo terminal and the exact XAUUSD contract. Its documented Python MT5 connector depends on the local Windows terminal, so it is not currently a drop-in integration for this Linux-based app. Do not enable order placement as part of this adoption.
- References: [Orallexa](https://github.com/alex-jb/orallexa-ai-trading-agent) and [Vibe-Trading](https://github.com/HKUDS/Vibe-Trading). We are adapting workflow ideas rather than copying their source code.

## Current implementation status

- Separate strategy entry points now exist: `bots/gold-zec/strategy/zec.py` and `bots/gold-zec/strategy/gold.py`.
- Binance ZEC and Yahoo Gold scanner endpoints drop unfinished candles. The ZEC AI feed uses explicit UTC timestamps and reports the end time of its latest completed 1h candle; the Gold AI feed reports the completed 1h candle boundary. Gold chart/quote data are separately served by the local Vantage MT5 bridge, with stale state shown in the dashboard.
- An offline OHLCV CSV backtester exists with close-of-bar signals, next-bar-open entries, conservative same-bar stop/target handling, holding limits, yearly/regime breakdowns, explicit round-trip cost input, and a max-holding-window embargo for chronological holdouts. ZEC 5m/15m runs require separate higher-timeframe CSV data to reproduce the trend filter. Yahoo Gold 4h bars include only complete consecutive hourly blocks; session checks use the signal candle's close time.
- Gold chart and displayed quote use Vantage MT5 XAUUSD; Gold AI analysis and scanner still use Yahoo Finance `GC=F`. The product mismatch is shown in the workspace; Gold research records stay isolated in `gold-gc-signals`.
- A read-only `AcmeQuoteBridge` transports XAUUSD/ZECUSD quote, M1 history, and tick-built seconds to the local app. A separate `AcmeDemoBot` can report and send demo orders for Gold and ZEC after its per-instrument control is enabled. Both EAs are installed on this machine but not attached; there is no current bot heartbeat and the Vantage ZEC store has no bars yet.
- AI analysis now includes the latest timeframe-specific rule-scanner snapshots for its own instrument, with freshness based on the source candle close time. Missing/stale scanner context is labeled and included in the prompt; the display calls it a hypothesis, not an order signal.
- Separate Pine v6 study indicators are prepared in `tradingview/zec/` and `tradingview/gold/`. They draw bar-close conditions and expose manually selectable alerts; they have not yet been compiled in TradingView, and the Gold script's chart feed must be checked against the GC=F research proxy.
- The `/gold` and ZEC workspaces display their separate candidate rules and manual paper journals. The journal requires a stop, records product-specific setup, strategy version, plan adherence, exit reason, and lesson; R-based summary stats span all closed entries, grouped by setup and plan adherence, while entries are paginated. Quote PnL is gross and excludes product costs and broker contract multipliers.
- The paper journal has an optional equity/risk-budget calculator that estimates ZEC coin units or Gold `GC=F` proxy ounces from entry-to-stop distance. It checks stop direction and explicitly excludes costs and product multipliers; it does not convert an estimate to broker order size.
- `/analytics` now reads the manual paper-journal collection, reports ZEC and Gold independently in R, and does not combine incompatible product quote PnL. Scanner signal history remains separate from user-entered journal performance.
- The analytics page surfaces descriptive setup and plan-adherence differences only when each group has at least five closed records with valid R. The display frames them as review prompts, not causal conclusions or strategy-selection advice.
- First chronological 70/30 summaries, a predeclared stop/target sensitivity sweep, and fixed-rule quarterly 1h walk-forward results are recorded in `docs/research-status.md`. ZEC changes sign quarter to quarter; Gold is near flat at 5 bps and degrades at 10 bps. No candidate advances to broker use.
- The strategies remain hypotheses only. A first chronological backtest pass exists, but training and holdout results are inconsistent; see `docs/research-status.md`. No live-trading readiness is established.

## Current code to retain or replace

- Retain: dashboard shell, chart library, common indicator utilities, ZEC Futures client, signal journal schema, and analytics.
- Keep separate strategy decisions in each instrument module while sharing indicator calculations, candle handling, and signal output formatting.
- Replace after data confirmation: the Yahoo `GC=F` Gold scanner/research feed with matched historical XAUUSD data and costs. Keep Gold separate from ZEC during the migration.
- Continue excluding archived BTC/ETH/SOL/Silver, meme, whale, and broad-market projects unless a specific component is shown to improve ZEC or Gold research.
- The obsolete `/hyperliquid/[coin]` redirect into Gold was removed so an old venue route cannot silently open the wrong instrument. The source prototypes remain under `archive/` for recovery.

## Relevant tooling

- Backtest Expert: primary guide for validation and robustness.
- Pine Script Agent Kit: source review and TradingView manual verification for future Pine indicators/alerts.
- Crypto Derivatives Tracking: use selectively for ZEC market concepts; its installed scripts need an exchange client implementation and should not be treated as a live data source as-is.
