# Trading Desk Crew

Six agents for Claude Code that run the routine around your trading on a TradingView chart: lines, alerts, risk limits, review and measurement. **They never place a trade.** You decide and you click.

| Agent | Job |
|---|---|
| **Scout** | Reads your chart top-down and draws straight red and green trend lines that do not cut candles |
| **Sentinel** | Creates and cleans price alerts, checks each one against its message, keeps a log |
| **Marshal** | Holds your day to your own limits: GO, CAUTION or STOP, and the lot for a stop |
| **Warden** | Reviews a trade you are thinking of: Take, Maybe or Skip |
| **Mentor** | Logs trades, writes the day note, reviews your history with sample sizes |
| **Quant** | Measures a claim (for example session hours) and says what the data cannot show |

`/crew morning`, `/crew check` and `/crew close` run them in order through the day.

## What makes it different
- **It cannot place a trade.** The tool server behind it has no tool that clicks, types or runs code in the app, so this is a property of the tools, not only of the instructions.
- **Alerts are verified.** Every alert is read back after saving; a wrong level is reported, not trusted. A level on the wrong side of price is refused.
- **Numbers come from tested scripts**, not from the model: the day's limits and lot size (23 tests), the journal review and the session statistics.
- **It says what it does not know.** No news tool, so no invented news. Every measured result carries its sample size.

## Get started
1. Read `trading-crew/guides/INSTALL.md` (about 20 to 40 minutes the first time; you need Claude Code, Node and TradingView Desktop).
2. Fill in `trading-crew/profile/trader-profile.md`; `profile/sample-profile.md` is a worked example.
3. Say: `Scout, top-down on my chart`.

Also in the box: `guides/CHEAT-SHEET.md`, `guides/FAQ.md`, a guide per agent with a real example output in `guides/agents/`, and `evidence/EVIDENCE.md` (what was tested, what went wrong and was fixed, and what is still limited).

## Know before you buy
- **It drives the TradingView Desktop app on your computer through its debug port.** TradingView's Terms of Use restrict automated access, TradingView has not endorsed this tool, and you use it at your own risk. Read `DISCLAIMER.md`.
- **Not financial advice, no results promised.** It does not find trades or tell you what to trade.
- It needs Claude Code (with its own usage cost), Node 18+, and TradingView Desktop. It can break when TradingView updates.
- Tested on macOS with a gold chart. Other instruments need your own point value in the profile.

Licence: MIT, see `trading-crew/LICENSE-TERMS.md`. The tool server is bundled in `trading-crew-mcp/` and is open source (MIT): https://github.com/your-username/trading-crew-mcp
