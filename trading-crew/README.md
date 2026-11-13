# Trading Crew

Six Claude Code agents that work on your TradingView Desktop chart, modelled on the Freelance Crew structure (named agents, shared knowledge, a profile folder, a workspace folder, a "full crew" run, typed confirmation before anything leaves the machine).

| Agent | Job | Writes to |
|---|---|---|
| **Scout** | Top-down analysis and chart lines (D, H4, H1, M15) | TradingView drawings |
| **Sentinel** | Creates, checks and cleans price alerts, keeps the alert log | TradingView alerts, `docs/alerts-log.csv` |
| **Marshal** | Day-level risk: trades, profit and loss, losses in a row, cool-down, lot for a stop. Says GO / CAUTION / STOP. Numbers come from a tested script | `trading-crew/workspace/risk-state.md` |
| **Warden** | Red-teams a trade you are thinking of taking: stop size, lot, daily limits, verdict Take / Maybe / Skip | nothing (read only) |
| **Mentor** | Journal and review: trade history patterns, weekly report | `trading-crew/workspace/` |
| **Quant** | Measures claims: session hours, ranges, how often alert touches hold. Always states the sample size | `trading-crew/workspace/data/`, notes in `workspace/setups/` |

Claude Code reads the agents from `.claude/agents/`; this folder keeps the versioned copies plus the rules and data they share.

## Folders
- `profile/trader-profile.md` : your rules (instrument, timeframe, risk, daily limits). Agents read this first. Edit it when your rules change.
- `knowledge/` : pointers to your own method notes in `learning/knowledge-base/` (playbook, account analysis, tests), if you keep them. Optional; the agents work from the profile alone when they are missing.
- `workspace/` : `journal.csv` (one row per trade you tell Mentor about), `daily/` (end-of-day notes), `setups/` (Scout's saved analyses).
- `agents/` : `scout.md`, `sentinel.md`, `warden.md`, `mentor.md`, `quant.md`, `marshal.md` (the versioned copies; `install.sh` puts them in `.claude/agents/`, which is gitignored).
- `commands/crew.md` : the "full crew" run, installed as `/crew`.

## How to use
- "Scout, top-down on gold" : draws lines, gives bias and levels.
- "Sentinel, new alerts" : refreshes alerts around the lines and logs them.
- "Marshal, where does my day stand?" / "Marshal, lot for an 8 point stop".
- "Warden, I want to sell at 3912" : gives the verdict with stop, lot and risk. You place the trade.
- "Mentor, log my trade" / "Mentor, weekly review".
- `/crew morning` (Scout, Sentinel, Mentor), `/crew check` (what fired, are lines still valid, Warden if you name a trade), `/crew close` (journal, day note, clean-up), `/crew` or `/crew full` (morning then check). The command acts as the desk head and shows a status line between stages.

## The MCP and TradingView-only access
- The crew uses its own server, **trading-crew-mcp** (https://github.com/your-username/trading-crew-mcp, written from scratch, 19 tools). It is registered for this project as `trading-crew` in `.mcp.json`, so the tools are named `mcp__trading-crew__*`.
- Install: `trading-crew/install.sh`, then restart Claude Code. It needs TradingView running with its debug port (`tools/tradingview/start.sh`).
- The agents can reach **only** these tools plus local file tools. No web search, no other connectors. Each agent has an explicit tool list in its file under `agents/`.
- The MCP has no tool that clicks the UI, types, or runs page code, so no agent can reach the order panel or place a trade. "Never places a trade" is enforced by what exists, not only by instructions.
- Warden has no write tools at all, not even Bash.
- The old `tradingview` MCP, if you still have it registered at user level, is not used by the crew.

## Rules that apply to every agent
1. **No agent ever places, modifies or closes a trade.** No clicking in the order panel. You decide and you click.
2. **Gold (XAUUSD) only** until the TradingView account reaches $1,000. Any request for lines or alerts on another instrument gets the warning and nothing is created.
3. **Named layouts.** Work happens on the layout named in `profile/trader-profile.md`. Never change the symbol on the open chart. Restore the timeframe you changed.
4. **M15 is the entry timeframe.** Higher timeframes give direction only.
5. **Alerts fire on a touch, not a candle close.** Every alert message says what the M15 close must do before a trade is valid.
6. **Report what happened.** If a tool fails, say so. No invented prices, news or results. News with no dated source is "not found".
7. **Private.** Account numbers, balances and trade history stay in this repo and on this machine. Nothing is sent to outside services except plain market searches.

## Known limits
- `create_alert` and `modify_alert` read each alert back and fail if the stored level differs, so Sentinel no longer has to hunt for drift. Sentinel still checks older alerts.
- TradingView must be running with the debug port: `tools/tradingview/start.sh`.
- The agents only pick up the new server after Claude Code is restarted.
- Run one client against the chart at a time. Two clients (for example two agents, or an agent and a script) loading history or changing the zoom together can leave the chart scrolled to the wrong place. `/crew` runs its stages one after another for this reason.
- Webhook alerts to the AI need 2FA on TradingView and are not set up (`tools/tradingview/alert-webhook.js`).
- Nothing here has a proven edge. The trader-playbook and touch-vs-close notes say what is measured and what is not.
