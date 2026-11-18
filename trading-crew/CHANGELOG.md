# Changelog

## 0.1.0 (first release candidate)
- Lot gate in Marshal: give it the lot you plan to use and it says STOP when the lot is above the cap or risks more than your one-trade limit. Good-day rule: after a day that made a set amount, the next day's lot cap is halved.
- Money register (`tools/register.py`): records equity, deposits, money taken out to use and money set aside for a goal fund; says what to sweep out of the account each week and how far the goal fund is. It moves no money.
- One self-contained zip: the tool server is bundled, so installing needs no git and no GitHub download.
- Pre-trade check and rule-adherence report added to Marshal and Mentor (numbers only, tested).
- Six agents: Scout (chart lines), Sentinel (alerts), Marshal (day-level risk), Warden (trade review), Mentor (journal and review), Quant (measurement).
- `/crew` desk-head command with morning, check, close and full modes.
- Own MCP server: 21 tools, none of which can click the interface or place an order. Alerts are read back and verified. Lines refuse to cross candles, and `suggest_chain` finds clean chains. All chart calls run one at a time with time limits.
- Scripts with 34 tests (risk limits, journal review, session stats); tool server with 12 unit tests and a 23-check live self-test.
- Clean-install test: the release zip installed into an empty folder and all six agents run from it. See `evidence/EVIDENCE.md`.
- Known limits: needs TradingView Desktop with its debug port; one client at a time on the chart; depends on TradingView's internal calls; alert history is short.
