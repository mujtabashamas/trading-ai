# Install guide

Plan for about 20 to 40 minutes the first time. Most of it is TradingView setup and filling in your profile.

## Before you start
Check these in a terminal (on a Mac, open the **Terminal** app):
- **Claude Code:** `claude --version`. If "command not found", install it from Anthropic: https://claude.com/claude-code
- **Node 18 or newer:** `node --version`. If missing: https://nodejs.org
- **TradingView Desktop** with a chart open, signed in.

## Steps
1. **Unzip the package.** It creates a folder named `trading-desk-crew-0.1.0`.
2. **Open a terminal in that folder.** Type `cd ` (with a space), drag the `trading-desk-crew-0.1.0` folder onto the Terminal window, and press Enter.
3. **Start TradingView Desktop with its debug port.** Quit TradingView first if it is running, or the flag is ignored. On macOS: `open -a TradingView --args --remote-debugging-port=9222`. The port listens on your own machine only; do not expose it to a network.
4. **Run the installer:** `./install.sh` (if it says "permission denied", run `bash install.sh`). It installs the tool server that is bundled in this package (`trading-crew-mcp/`, MIT licensed) with npm (this needs an internet connection once), installs the agents and the `/crew` command into `.claude/` in this folder, registers the server for this folder, and runs a live self-test against your chart.
5. **Fill in your profile.** Open `trading-crew/profile/trader-profile.md` in any text editor. The section "Limits Marshal uses" is a table: change the **Value** column to your own plain numbers. Fill in your instrument and your TradingView layout name too. `profile/sample-profile.md` is a filled-in fictional example.
6. **Start Claude Code from this same folder:** in the terminal, still in `trading-desk-crew-0.1.0`, type `claude`. If you start it anywhere else it will not find the agents.
7. **Try it:** `Scout, top-down on my chart`, then `Marshal, where does my day stand?`.

## If something fails
- *"Cannot reach TradingView"*: TradingView is not running with the debug port. Quit it and start it as in step 3.
- *"No TradingView chart tab is open"*: open a chart in the app.
- *Agents or tools not found*: Claude Code was not started from the `trading-desk-crew-0.1.0` folder, or was running when you installed (restart it).
- *The self-test fails on alerts*: you may not be signed in to TradingView in the app, or TradingView changed its internals. Run `cd trading-crew-mcp && npm run selftest` (inside this folder) and read which check failed.
- *Marshal reports an error about a value*: a number in the profile table is not a plain number, or a loss limit has a minus sign.

## Uninstall
Delete `.claude/agents/{scout,sentinel,marshal,warden,mentor,quant}.md` and `.claude/commands/crew.md`, run `claude mcp remove trading-crew --scope project`, and delete this folder (the tool server is inside it). Your journal and notes stay in `trading-crew/workspace/`.
