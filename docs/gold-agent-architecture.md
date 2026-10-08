# Gold agent architecture

## Goal and boundary

Build a Gold-only system that can observe the user's Vantage MT5 demo, explain rule-based Gold setups, simulate outcomes, and later monitor demo orders. Keep the current ZEC workspace and strategy separate.

The system is a research and learning tool. AI agents can analyze and critique a structured proposal, but they cannot invent an order, change risk limits, or call the broker. The current app has a separate deterministic MT5 demo EA for Gold and ZEC; it starts paused and can only send orders after explicit per-instrument enablement and a runtime demo-account check. It is not AI-controlled. Live order capability remains out of scope.

**Implementation note (2026-09-26):** this document describes the target Gold-agent boundaries and future research pipeline, not every shipped component. The current `AcmeQuoteBridge` and optional `AcmeDemoBot` setup, controls, and known runtime gaps are documented in [mt5-bridge.md](mt5-bridge.md). In this workspace, the EAs are installed but not attached, so no broker heartbeat or live MT5 chart updates are currently verified.

## Component map

```mermaid
flowchart LR
  MT5[ Vantage MT5 demo terminal ] --> Adapter[ Local MT5 data adapter ]
  Adapter --> Ingest[ Validate / normalize / tag source ]
  Ingest --> Store[(Gold market and account snapshots)]
  Store --> Rules[ Deterministic Gold strategy engine ]
  Rules --> Guard[ Data and risk gates ]
  Guard --> Proposal[ Immutable setup proposal ]
  Proposal --> Review[ Bull / Bear / Judge research review ]
  Review --> Dash[ Gold dashboard and journal ]
  Guard --> Sim[ Paper simulator ]
  Sim --> Store
  MT5 -. later, demo only and separately approved .-> DemoExec[ Demo execution adapter ]
  DemoExec --> MT5
```

The dashboard is the monitoring and learning surface. It does not host the MT5 terminal or become the execution authority. The Python service owns data normalization, strategy evaluation, paper simulation, and monitoring; the Next.js app reads their versioned records.

## Trust boundaries

- **MT5 terminal and adapter:** run locally on the user's computer. Keep the terminal and any adapter endpoint off the public internet. The adapter owns the broker login locally; never write passwords, account IDs, or tokens to source files, prompts, dashboard records, or logs.
- **Market data:** only completed broker candles may trigger a rule evaluation. Every quote and candle includes broker, account environment (`demo`), exact symbol, timeframe, source timestamp, receipt timestamp, and data freshness. Broker server time is normalized to UTC while the original timestamp is retained.
- **AI review:** send only the minimum market and strategy evidence required. Do not send broker secrets. Treat all model output as untrusted text; it cannot set lots, stops, or submit orders.
- **Dashboard/API:** authentication is required. The dashboard can display adapter health and demo account state, but its network path cannot bypass the strategy and risk gates.
- **Mode identity:** demo/live status comes from the terminal's actual server/account connection and adapter verification, not from a UI toggle or model claim. Unknown account mode fails closed.

## Data contracts

Keep the current Yahoo `GC=F` history as a separately labeled research feed. Do not blend it with Vantage records or silently substitute one source for the other. Use a stable product key such as `vantage:<server>:<symbol>` after the exact symbol is confirmed.

Each normalized bar should contain:

```text
product_key, broker, environment, symbol, timeframe,
open_time_utc, close_time_utc, open, high, low, close, volume,
bid, ask, spread, source, received_at_utc, is_complete
```

Store symbol specifications separately and version them with an observed timestamp: contract size, digits, tick size, tick value, minimum volume, volume step, margin/leverage information, trading sessions, commission, and swap. Recheck these in MT5 when they change; do not hardcode generic Gold lot assumptions. Standard `XAUUSD` and `XAUUSD247` must have different product keys and strategy/session rules.

The adapter should publish account identity in a redacted form (demo/live, server label, currency, balance/equity, margin, and a stable local connection ID). It should not publish the login number or password.

## Runtime stages

### 1. Observe

Read completed bars, current bid/ask, symbol specifications, account status, and open demo positions. Health checks must report stale data, terminal disconnects, market closures, unknown symbol metadata, or unusual spread. The first version is read-only.

### 2. Research and decide

The deterministic Gold strategy consumes only a declared product feed and versioned rules. It emits a proposal with the input bar IDs, strategy version, regime, setup, conditions, invalidation, and reasons for abstaining. The proposal is immutable so later review can reproduce what the system knew at that time.

The Bull and Bear analysts each receive the same evidence independently. The Judge can summarize their disagreement and the rule engine's proposal. They can recommend `WATCH` or `NO_SETUP` for research display; they cannot edit the proposal or make it executable. This uses Orallexa's debate pattern without treating agreement as proof or a vote as a signal.

### 3. Simulate

Initially, all candidate setups go to the existing paper journal/simulator. Record bid/ask-aware simulated fills, spread, assumed slippage, any commission/swap, strategy version, and exit reason. Keep broker demo fills separate from internally simulated fills.

### 4. Monitor

The Gold dashboard should show, in this order:

1. Connection and environment health, data source, symbol, and last completed bar.
2. Current spread and symbol-spec version; stale or missing values are prominent.
3. Strategy state (`setup`, `watch`, `no setup`, or `blocked`) and machine-readable gate reasons.
4. Bull/Bear/Judge review tied to the proposal ID and exact source timestamps.
5. Paper results and, later, a read-only view of demo orders/positions with reconciliation status.
6. An audit timeline for data, strategy version, proposal, AI review, paper event, and operator action.

## Risk and failure gates

The deterministic guard blocks proposal progression when data is stale/incomplete, symbol specs are unknown, the instrument does not match the configured product, the session is closed, spread exceeds a predeclared limit, or required account/margin data is unavailable. Initial risk parameters are research settings, not recommendations.

Before any future demo order adapter is built, specify and test max position size, max risk per trade, daily loss limit, max open exposure, duplicate-order prevention, stop-distance checks, order/quote freshness, and an operator kill switch. The adapter must verify demo identity at connection and again before a write; rejection or ambiguity means no order. The AI process must not have write-capable broker tools.

## Backtest and promotion gates

Vibe-Trading informs the tool-driven research workflow; the existing app remains the canonical project database and dashboard. A Gold strategy version is not promoted because the AI agrees with it or because a single backtest is profitable.

1. Freeze exact entry, exit, stop, sizing, session, and no-trade rules before evaluating a version.
2. Build historical data from the same Vantage product if available. Keep `GC=F` comparisons labeled as proxy research.
3. Validate timestamps, missing bars, contract changes, spread and cost assumptions, and completed-bar timing. Use bid/ask-aware fills, adverse slippage, financing, and order rejection assumptions where data permits.
4. Preserve chronological validation and untouched holdout periods; add rolling walk-forward folds and regime breakdowns. Track expectancy in R, drawdown, exposure, trade count, cost sensitivity, and parameter plateaus.
5. Record forward paper results before trying broker demo orders. Require multiple market conditions and a sufficient sample; show uncertainty when the sample is small. The current weak/unstable Gold evidence means the existing strategy remains a hypothesis.
6. Any strategy or feed change creates a new version and restarts its validation record. Never tune against an already inspected holdout.

## Adapter choice after MT5 installation

First inspect the user's actual terminal OS, server name, symbol, and account specification. Vibe-Trading documents an MT5 Python connector that requires the local Windows MT5 terminal. If the user's terminal environment is compatible, evaluate its connector with read-only access first. Otherwise keep the same adapter contract and choose a locally hosted bridge that can only publish the required read data. Do not expose an MT5 terminal or an MCP server publicly.

## Build sequence

1. Log into the Vantage demo MT5 terminal and confirm standard `XAUUSD` versus `XAUUSD247`, symbol specifications, and history availability.
2. Add the source-tagged Vantage data adapter in read-only mode; retain Yahoo `GC=F` as a separate research source.
3. Add data-quality and connection-health status to the Gold dashboard.
4. Rebuild the Gold backtest inputs from broker-matched data and realistic costs; do not carry proxy performance labels over.
5. Route deterministic proposals into paper simulation and the existing journal; add reproducible logs and version IDs.
6. Add the Bull/Bear/Judge review to those proposals, with outputs stored and attributable to source timestamps.
7. Run forward paper observation and resolve failures before considering demo order placement. Live execution is not part of this plan.
