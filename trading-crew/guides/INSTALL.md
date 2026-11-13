# Install guide

You need: Node 18 or newer, the Claude Code CLI, git, and TradingView Desktop with a chart open.

1. **Unzip** the package into the folder you will start Claude Code in.
2. **Start TradingView Desktop with its debug port.** On macOS: `open -a TradingView --args --remote-debugging-port=9222`. Close TradingView first if it is already running, or the flag is ignored. The port listens on your own machine only; do not expose it to a network.
3. **Run the installer** from the unzipped folder: `./install.sh`. It downloads the MCP server (trading-crew-mcp, MIT licensed) into `~/trading-crew-mcp`, installs the agents and the `/crew` command into `.claude/`, registers the server for this folder, and runs a live self-test against your chart.
4. **Fill in your profile.** Open `trading-crew/profile/trader-profile.md` (created from the template) and fill in your instrument, layout name, risk per trade and daily limits. Marshal takes every limit from the table in that file. `profile/sample-profile.md` is a filled-in fictional example.
5. **Restart Claude Code** in that folder so it loads the new server and agents.
6. **Try it:** `Scout, top-down on my chart`, then `Marshal, where does my day stand?`.

## If something fails
- *"Cannot reach TradingView"*: TradingView is not running with the debug port. Quit it and start it as in step 2.
- *"No TradingView chart tab is open"*: open a chart in the app.
- *Agents or tools not found*: you did not restart Claude Code after step 3.
- *The self-test fails on alerts*: you may not be signed in to TradingView in the app, or TradingView changed its internals. Run `cd ~/trading-crew-mcp && npm run selftest` and read which check failed.

## Uninstall
Delete `.claude/agents/{scout,sentinel,marshal,warden,mentor,quant}.md`, `.claude/commands/crew.md`, run `claude mcp remove trading-crew --scope project`, and delete `~/trading-crew-mcp`. Your journal and notes stay in `trading-crew/workspace/`.
