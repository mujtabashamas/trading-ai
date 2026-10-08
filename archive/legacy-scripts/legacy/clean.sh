#!/usr/bin/env bash
#
# Clean all databases and logs across all trading bots.
# Usage: ./clean.sh
#

set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
DIM='\033[2m'
RESET='\033[0m'

# --- Database cleanup ---

# Binance signals DB
echo -e "[1/7] binance-signals DB${RESET}"
if [[ -f "$ROOT/binance-signal-generator/.venv/bin/python" ]]; then
    "$ROOT/binance-signal-generator/.venv/bin/python" -c "
import os, sys
from pathlib import Path

env_path = Path('$ROOT/binance-signal-generator/.env')
if env_path.exists():
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            key, _, value = line.partition('=')
            key, value = key.strip(), value.strip().strip('\\'\"')
            if key and key not in os.environ:
                os.environ[key] = value

uri = os.getenv('MONGO_URI', '')
if not uri:
    print('  No MONGO_URI found, skipping')
    sys.exit(0)

from pymongo import MongoClient
client = MongoClient(uri, serverSelectionTimeoutMS=5000)
db = client['binance-signals']
db['signals'].delete_many({})
db['signals'].drop_indexes()
try:
    db['tracker_signals'].delete_many({})
    db['tracker_signals'].drop_indexes()
except Exception:
    pass
" 2>&1 || { echo -e "  ${DIM}Skipped - check MONGO_URI in binance-signal-generator/.env${RESET}"; true; }
else
    echo -e "  ${DIM}Skipped (no venv)${RESET}"
fi

# Top-token-bot DB
echo -e "[2/7] top-token-bot DB${RESET}"
if [[ -f "$ROOT/top-token-bot/.venv/bin/python" ]]; then
    "$ROOT/top-token-bot/.venv/bin/python" -c "
import os, sys
from pathlib import Path

env_path = Path('$ROOT/top-token-bot/.env')
if env_path.exists():
    with open(env_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            key, _, value = line.partition('=')
            key, value = key.strip(), value.strip('\\'\"')
            if key and key not in os.environ:
                os.environ[key] = value

uri = os.getenv('MONGO_URI', '')
if not uri:
    print('  No MONGO_URI found, skipping')
    sys.exit(0)

from pymongo import MongoClient
client = MongoClient(uri, serverSelectionTimeoutMS=5000)
db = client['top-token-bot']
result = db['signals'].delete_many({})
db['signals'].drop_indexes()
" 2>/dev/null || echo -e "  ${DIM}Skipped (connection failed)${RESET}"
else
    echo -e "  ${DIM}Skipped (no venv)${RESET}"
fi

# --- Log cleanup ---

echo -e "[3/7] binance-signal-generator logs & state${RESET}"
[[ -d "$ROOT/binance-signal-generator/logs" ]] && rm -f "$ROOT/binance-signal-generator/logs/"*.log "$ROOT/binance-signal-generator/logs/"*.log.prev "$ROOT/binance-signal-generator/logs/"*.csv "$ROOT/binance-signal-generator/logs/"*.json 2>/dev/null || true

echo -e "[4/7] hl-signal-generator logs & state${RESET}"
[[ -d "$ROOT/hl-signal-generator/logs" ]] && rm -f "$ROOT/hl-signal-generator/logs/"*.log "$ROOT/hl-signal-generator/logs/"*.log.prev "$ROOT/hl-signal-generator/logs/"*.csv "$ROOT/hl-signal-generator/logs/"*.json 2>/dev/null || true
rm -f "$ROOT/hl-signal-generator"/paper_state*.json 2>/dev/null || true

echo -e "[5/7] top-token-bot logs & state${RESET}"
[[ -d "$ROOT/top-token-bot/logs" ]] && rm -f "$ROOT/top-token-bot/logs/"*.log "$ROOT/top-token-bot/logs/"*.log.prev "$ROOT/top-token-bot/logs/"*.json 2>/dev/null || true

echo -e "[6/7] hl-bot-monitor state${RESET}"
rm -f "$ROOT/hl_bot_monitor/"*.pid 2>/dev/null || true

echo -e "[7/7] PID & nohup files${RESET}"
rm -f "$ROOT"/*.pid "$ROOT"/.*.pid "$ROOT"/nohup.out 2>/dev/null || true
rm -f "$ROOT/binance-signal-generator"/.*.pid "$ROOT/binance-signal-generator"/nohup.out 2>/dev/null || true
rm -f "$ROOT/hl-signal-generator"/.*.pid "$ROOT/hl-signal-generator"/nohup.out 2>/dev/null || true
rm -f "$ROOT/top-token-bot"/.*.pid "$ROOT/top-token-bot"/nohup.out 2>/dev/null || true

echo "Done."
