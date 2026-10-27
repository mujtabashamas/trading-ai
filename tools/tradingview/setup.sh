#!/bin/bash
# Installs the community TradingView MCP server (tradesdontlie/tradingview-mcp, MIT) at the commit that was
# code-reviewed, registers it with Claude Code for this project only, and installs the deny rules.
# macOS/Linux. On Windows run the same steps by hand and use launch_tv_debug.bat from the project.
set -euo pipefail

REPO="https://github.com/tradesdontlie/tradingview-mcp.git"
PINNED_COMMIT="c05b8f5"   # reviewed 2026-10-26: no install scripts, only TradingView domains contacted
DIR="${TV_MCP_DIR:-$HOME/mcp/tradingview-mcp}"
PROJECT_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

if [ ! -d "$DIR/.git" ]; then
  mkdir -p "$(dirname "$DIR")"
  git clone "$REPO" "$DIR"
fi
git -C "$DIR" fetch --quiet origin
git -C "$DIR" checkout --quiet "$PINNED_COMMIT"
(cd "$DIR" && npm install --ignore-scripts)

cd "$PROJECT_ROOT"
claude mcp add tradingview --scope local -- node "$DIR/src/server.js" || true

mkdir -p .claude
if [ ! -f .claude/settings.local.json ]; then
  cp tools/templates/claude/settings.local.json.example .claude/settings.local.json
  echo "Installed deny rules in .claude/settings.local.json"
else
  echo ".claude/settings.local.json exists: merge tools/templates/claude/settings.local.json.example by hand"
fi

cat <<MSG

Next:
 1. Quit TradingView, then launch it with the debug port:  $DIR/scripts/launch_tv_debug_mac.sh
 2. Disconnect any live broker in the Trade panel.
 3. Restart Claude Code in this project and run /mcp to confirm "tradingview" is connected.
 4. When finished, quit TradingView and reopen it normally to close port 9222.
MSG
