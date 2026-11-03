#!/usr/bin/env bash
# Start TradingView Desktop (macOS) with the debug port the TradingView MCP connects to.
# Usage: tools/tradingview/start.sh [port]     (default 9222)
set -euo pipefail

PORT="${1:-9222}"
APP="/Applications/TradingView.app"
[ -d "$APP" ] || APP="$HOME/Applications/TradingView.app"
[ -d "$APP" ] || { echo "TradingView.app not found in /Applications or ~/Applications" >&2; exit 1; }

if curl -s "http://127.0.0.1:$PORT/json/version" >/dev/null 2>&1; then
  echo "TradingView already running with debug port $PORT"
  exit 0
fi

# A normal (non-debug) instance must be closed first, or the flag is ignored.
if pgrep -x TradingView >/dev/null 2>&1; then
  echo "Closing the running TradingView..."
  osascript -e 'tell application "TradingView" to quit' || true
  for _ in $(seq 1 10); do pgrep -x TradingView >/dev/null 2>&1 || break; sleep 1; done
fi

open -a "$APP" --args --remote-debugging-port="$PORT"

for _ in $(seq 1 20); do
  if curl -s "http://127.0.0.1:$PORT/json/version" >/dev/null 2>&1; then
    echo "TradingView ready, debug port $PORT. Restart Claude Code's MCP (/mcp) if it was connected before."
    exit 0
  fi
  sleep 1
done
echo "Started, but port $PORT isn't answering yet. Check: curl http://127.0.0.1:$PORT/json/version" >&2
exit 1
