#!/usr/bin/env bash
# Set up the Trading Desk Crew: install the agents and the /crew command into .claude/, and register the MCP server.
# Usage: ./install.sh [path-to-trading-crew-mcp]     (run from the folder you will start Claude Code in)
# Needs Node 18+, the Claude Code CLI and TradingView Desktop.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [ -d "$HERE/trading-crew/agents" ]; then      # release layout: install.sh sits next to trading-crew/
  REPO="$HERE"; CREW="$HERE/trading-crew"
else                                              # dev layout: install.sh sits inside trading-crew/
  REPO="$(cd "$HERE/.." && pwd)"; CREW="$HERE"
fi
if [ -n "${1:-}" ]; then MCP="$1"
elif [ -d "$HERE/trading-crew-mcp" ]; then MCP="$HERE/trading-crew-mcp"      # bundled in the release zip
else MCP="$HOME/trading-crew-mcp"; fi

command -v node >/dev/null || { echo "Node 18+ is required (https://nodejs.org)" >&2; exit 1; }
command -v claude >/dev/null || { echo "The Claude Code CLI is required" >&2; exit 1; }

if [ ! -d "$MCP" ]; then
  command -v git >/dev/null || { echo "git is needed to download the tool server (it is not bundled in this folder)" >&2; exit 1; }
  echo "Getting trading-crew-mcp into $MCP ..."
  git clone https://github.com/your-username/trading-crew-mcp "$MCP"
fi
(cd "$MCP" && npm install --silent)

echo "Installing agents and the /crew command into $REPO/.claude/ ..."
mkdir -p "$REPO/.claude/agents" "$REPO/.claude/commands"
cp "$CREW"/agents/*.md "$REPO/.claude/agents/"
cp "$CREW"/commands/*.md "$REPO/.claude/commands/"

if [ ! -f "$CREW/profile/trader-profile.md" ]; then
  cp "$CREW/profile/trader-profile.template.md" "$CREW/profile/trader-profile.md"
  echo "Created $CREW/profile/trader-profile.md from the template. Fill it in before you use the agents."
fi

echo "Registering the MCP server for this project (data goes to $CREW/workspace/data) ..."
(cd "$REPO" && claude mcp remove trading-crew --scope project >/dev/null 2>&1 || true)
(cd "$REPO" && claude mcp add trading-crew --scope project -e TV_DATA_DIR="$CREW/workspace/data" -- node "$MCP/src/server.js")

echo
echo "Check the connection (TradingView Desktop must be running with its debug port):"
(cd "$MCP" && npm run selftest --silent >/dev/null 2>&1 && echo "OK: the self-test passed against your chart") || echo "Not connected yet. Start TradingView with its debug port, then run: cd $MCP && npm run selftest"
echo
echo "Restart Claude Code in $REPO, then try: Scout, top-down on my chart"
