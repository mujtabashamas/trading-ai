#!/usr/bin/env bash
# Set up the Trading Crew in this repo: install the agents and register the trading-crew-mcp server.
# Usage: trading-crew/install.sh [path-to-trading-crew-mcp]
# Needs Node 18+, the Claude Code CLI and TradingView Desktop.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="$(cd "$HERE/.." && pwd)"
MCP="${1:-$HOME/acme/trading-crew-mcp}"

command -v node >/dev/null || { echo "Node 18+ is required (https://nodejs.org)" >&2; exit 1; }
command -v claude >/dev/null || { echo "The Claude Code CLI is required" >&2; exit 1; }

if [ ! -d "$MCP" ]; then
  echo "Getting trading-crew-mcp into $MCP ..."
  git clone https://github.com/your-username/trading-crew-mcp "$MCP"
fi
(cd "$MCP" && npm install --silent)

echo "Installing agents and the /crew command into .claude/ ..."
mkdir -p "$REPO/.claude/agents" "$REPO/.claude/commands"
cp "$HERE"/agents/*.md "$REPO/.claude/agents/"
cp "$HERE"/commands/*.md "$REPO/.claude/commands/"

echo "Registering the MCP server for this project ..."
(cd "$REPO" && claude mcp remove trading-crew --scope project >/dev/null 2>&1 || true)
(cd "$REPO" && claude mcp add trading-crew --scope project -- node "$MCP/src/server.js")

echo
echo "Check the connection (TradingView must be running with its debug port; tools/tradingview/start.sh starts it):"
(cd "$MCP" && node scripts/smoke.mjs >/dev/null 2>&1 && echo "OK: connected to the chart") || echo "Not connected yet. Start TradingView and run: node $MCP/scripts/smoke.mjs"
echo
echo "Restart Claude Code, then try: Scout, top-down on gold"
