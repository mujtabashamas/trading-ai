# FAQ

**Does it trade for me?** No. No agent can place, move or close a trade, because the tool server has no tool that can. It cannot click, type, or run code in the app.

**Does it give signals?** No. It draws lines, sets alerts you asked for, checks your plan against your own limits and reviews your own history. Every trade decision is yours. Nothing here is financial advice.

**Will it make me profitable?** There is no evidence for that and no claim of it. A tool that keeps you inside your own rules can reduce one common cause of losses; it cannot supply an edge.

**What does it cost to run?** The agents use Claude Code, which has its own usage cost. TradingView needs a plan that supports what you use. The MCP server is free and open source.

**Is it allowed by TradingView?** The tool server drives the TradingView Desktop app on your machine through its debug port. TradingView's Terms of Use restrict automated access, and TradingView has not endorsed this tool. You use it at your own risk and are responsible for complying with their terms. See `DISCLAIMER.md`.

**Does my data leave my computer?** The agents' prompts and the data they read go to Claude as part of using Claude Code. Your journal, profile and notes stay in the `trading-crew/` folder. Nothing is sent anywhere else by this package.

**Why gold only in the examples?** The author trades gold. Change the instrument and the point value in your profile for another market; check the lot maths for it.

**Why did an agent say "not checked" for news?** None of the agents has a news tool, on purpose, so they cannot make news up. Tell them what you know.

**Two agents at once?** Run one at a time. Two clients changing the same chart can leave the zoom in the wrong place.

**An alert I set shows a different level than I asked for.** The server reads every alert back after creating or changing it and reports a mismatch. If you see this, tell Sentinel to fix it with `modify_alert`.

**It stopped working after a TradingView update.** The tool server relies on the app's internal calls, which can change. Run `npm run selftest` in `~/trading-crew-mcp`, and check for an update to the server.
