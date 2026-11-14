# Trading Desk Crew: Risk & Journal

Two agents for Claude Code that keep your trading day inside your own rules, from your own trade journal. **They never touch a chart, a broker or a trade.** They only read and write files in this folder. You decide and you click.

| Agent | Job |
|---|---|
| **Marshal** | Holds your day to your own limits: trades a day, stop at profit, stop at loss, losses in a row, cool-down after a loss, risk per trade, lot cap. Says GO, CAUTION or STOP, gives the lot for a stop distance, and runs a **pre-trade check** on an entry, stop and target you type (numbers only, no chart) |
| **Mentor** | Logs your trades, writes the day note, and reviews your history: win rate, average win and loss, results by lot size and by day, the trade after a loss versus after a win, losses bigger than planned, and a **rule-adherence report** showing which trades broke your own limits and what they cost |

`/desk start`, `/desk check` and `/desk close` run them through the day.

## Why this exists
This keeps the count for you, says STOP when your own limit is hit, and shows in your own history where the money goes. There is no evidence that this improves trading results; it is a way to hold yourself to a plan you set when you were calm.

## What makes it different
- **It cannot place a trade or touch a chart.** It has no connection to TradingView, a broker or the internet. It reads and writes files here.
- **Numbers come from tested scripts**, not from the model: the day's limits and lot size (23 tests) and the journal review (8 tests).
- **It says what it does not know.** A journal with missing trades gives an unreliable state, and Marshal says so. Every review number carries its sample size.

## Get started
1. Read `trading-crew/guides/INSTALL.md` (about 15 to 30 minutes the first time, mostly filling in your profile; you need Claude Code and Python 3 installed, and a terminal).
2. Fill in `trading-crew/profile/trader-profile.md`; `profile/sample-profile.md` is a worked example.
3. Say: `Marshal, where does my day stand?` and `Mentor, log my trade: ...`.

## Know before you buy
- **Not financial advice.** It does not find trades, give signals or say what to trade. It checks your plan against your own limits. See `trading-crew/DISCLAIMER.md`.
- **No results promised.** There is no evidence it improves results, and it cannot supply an edge.
- It is advisory: it cannot stop you trading past a STOP.
- It needs Claude Code (with its own usage cost) and Python 3.
- Tested on macOS. Examples use gold; set your instrument's point value in the profile.

Licence terms: `trading-crew/LICENSE-TERMS.md`.
