# Setting up on another PC (gold: MT5 demo + TradingView)

Nothing here contains passwords, tokens or API keys. Put those in `apps/dashboard/.env.local`, which git ignores.

## 1. Repo and dashboard
1. `git clone https://github.com/your-username/trading-ai` then `cd apps/dashboard && npm install`.
2. Create `apps/dashboard/.env.local` with:
   - `SITE_PASSWORD=` a password you choose
   - `MT5_BRIDGE_TOKEN=` a new random token (`openssl rand -hex 32`)
   - `MONGO_URI=` your MongoDB connection string. Without it the login screen reports "Invalid password" even when the password is right, because the gate checks it through a database-backed route.
   - `OPENROUTER_API_KEY=` and `AI_MODEL=deepseek/deepseek-v4.1-flash` (only for the AI trader)
3. `npm run dev` (port 3000).

## 2. MT5 (demo account only)
1. Install MetaTrader 5 from MetaQuotes (macOS: the signed `.pkg`; Windows: the normal installer).
2. Log in to a **Vantage demo** account: File, Open an Account, search "Vantage", connect with your login. The server list only knows Vantage after this step, so the startup file cannot log in on a fresh install.
3. Copy `tradingview/AcmeQuoteBridge.ex5` and `AcmeDemoBot.ex5` into `MQL5/Experts`.
4. Tools, Options, Expert Advisors: tick **Allow WebRequest** and add `http://127.0.0.1:3000`.
5. Put the `.set` files from `tools/templates/mt5/` (rename, drop `.example`, fill in the token) in `MQL5/Presets`. Optional: `startup.ini.example` shows a config-file start.
6. Two charts, one EA each (MT5 allows only one EA per chart): **XAUUSD M1** with `AcmeQuoteBridge`, **XAUUSD M15** with `AcmeDemoBot`. Turn Algo Trading on.
7. The bot stays paused until enabled in the dashboard's Bot Desk. It trades demo money only.

## 3. AI trader (log-only, places no orders)
`cd apps/dashboard && node scripts/ai-trader.mjs`. It writes decisions to `.data/ai-decisions.jsonl`.

## 4. TradingView layout (Plus plan: 10 indicators per chart, 4 charts per tab)
Layouts, watchlists and alerts live in your TradingView account, so they appear when you log in. Save the layout first (Cmd/Ctrl+S) on the machine where you built it. Otherwise rebuild it:

| Pane | Timeframe | Indicators |
| --- | --- | --- |
| Top-left | D1 | EMA 21, EMA 55, Previous Day/Week Highs and Lows (community script) |
| Top-right | H1 | EMA 21, EMA 55, RSI 14, Previous Day/Week Highs and Lows, Liquidity Pro Map [ChartPrime] |
| Bottom-left | H4 | EMA 21, EMA 55, Previous Day/Week Highs and Lows, Visible Range Volume Profile |
| Bottom-right | M15 | EMA 21, EMA 55, RSI 14, ATR 14, Previous Day/Week Highs and Lows |

Symbol `VANTAGE:XAUUSD.TV` on all panes. Layout setup: symbol sync on, **interval sync off**, crosshair sync on. Watchlist adds `TVC:DXY` and `TVC:US10Y`. Time zone set to your own, 24-hour time. On a 2560x1440 screen the 2x2 grid fits comfortably with the order ticket and bottom account panel closed.

Keep the one-click Buy/Sell buttons off (gear, Trading) and the broker disconnected unless you are trading by hand.

## 5. TradingView MCP (optional, lets Claude read the charts)
This is an unofficial community project (`tradesdontlie/tradingview-mcp`, MIT). It may conflict with TradingView's terms of use and relies on undocumented internals.
- macOS/Linux: run `tools/tradingview/setup.sh`. It installs the reviewed commit (`c05b8f5`) with install scripts disabled, registers the MCP for this project, and copies the deny rules from `tools/templates/claude/settings.local.json.example` (blocks click, keyboard and script tools).
- Windows: do the same steps by hand and launch TradingView with the project's `launch_tv_debug.bat`.
- Then quit TradingView, launch it with the debug port 9222, restart Claude Code, and check `/mcp`. Close TradingView and reopen it normally when finished.
- What was built in TradingView is recorded in `docs/tradingview-state.md`.

## Safety notes
- Everything automated here is demo only. Never attach the demo EA to a live account.
- The decision loop and the bot have no proven edge.
- Rotate any key or password that was pasted into a chat.
