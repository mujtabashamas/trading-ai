#!/usr/bin/env bash
# Process manager for top-token-bot + web dashboard.
#
# Usage:
#   ./run.sh setup          Create venv, install deps, setup web
#   ./run.sh start          Start bot in background
#   ./run.sh stop           Stop bot
#   ./run.sh status         Check if running
#   ./run.sh logs           Tail log output
#   ./run.sh once           Run one scan cycle
#   ./run.sh web-start      Start web dashboard (port 3000)
#   ./run.sh web-stop       Stop web dashboard
#   ./run.sh web-status     Check web dashboard status
#   ./run.sh clean-db       Delete all signals from MongoDB
#   ./run.sh db-stats       Show signal counts

set -e

DIR="$(cd "$(dirname "$0")" && pwd)"
PID_FILE="$DIR/.bot.pid"
WEB_PID_FILE="$DIR/.web.pid"
LOG_FILE="$DIR/logs/bot.log"
WEB_LOG_FILE="$DIR/logs/web.log"

# Find python
if [ -x "$DIR/.venv/bin/python" ]; then
    PY="$DIR/.venv/bin/python"
else
    PY="$(command -v python3 2>/dev/null || true)"
fi

mkdir -p "$DIR/logs"

case "${1:-help}" in
    setup)
        echo "=== Setting up Python bot ==="
        if [ ! -d "$DIR/.venv" ]; then
            echo "Creating virtual environment..."
            python3 -m venv "$DIR/.venv"
        fi
        "$DIR/.venv/bin/pip" install --upgrade pip -q
        "$DIR/.venv/bin/pip" install -r "$DIR/requirements.txt" -q
        echo "Python deps installed."

        if [ ! -f "$DIR/.env" ] && [ -f "$DIR/.env.example" ]; then
            cp "$DIR/.env.example" "$DIR/.env"
            echo "Created .env from .env.example — edit it with your config."
        fi

        echo ""
        echo "=== Setting up web dashboard ==="
        if command -v node &>/dev/null; then
            cd "$DIR/web"
            npm install --silent 2>&1
            echo "Web deps installed."

            if [ ! -f "$DIR/web/.env.local" ] && [ -f "$DIR/web/.env.example" ]; then
                cp "$DIR/web/.env.example" "$DIR/web/.env.local"
                echo "Created web/.env.local — edit it with your config."
            fi
        else
            echo "Node.js not found. Install Node.js 18+ for the web dashboard."
        fi

        echo ""
        echo "=== Setup complete ==="
        echo "  Bot:   ./run.sh start"
        echo "  Web:   ./run.sh web-start"
        ;;

    start)
        if [ -z "$PY" ]; then
            echo "Error: python3 not found. Run: ./run.sh setup"
            exit 1
        fi

        if [ -f "$PID_FILE" ]; then
            PID=$(cat "$PID_FILE")
            if kill -0 "$PID" 2>/dev/null; then
                echo "Bot already running (PID $PID)."
                exit 1
            fi
            rm -f "$PID_FILE"
        fi

        [ -f "$LOG_FILE" ] && mv "$LOG_FILE" "${LOG_FILE}.prev"

        echo "Starting bot..."
        PYTHONUNBUFFERED=1 nohup "$PY" "$DIR/bot.py" >> "$LOG_FILE" 2>&1 &
        echo $! > "$PID_FILE"
        sleep 2

        if kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
            echo "Bot started (PID $(cat "$PID_FILE")). Log: $LOG_FILE"
        else
            echo "Bot failed to start. Last 20 lines:"
            tail -20 "$LOG_FILE" 2>/dev/null || true
            rm -f "$PID_FILE"
            exit 1
        fi
        ;;

    stop)
        if [ ! -f "$PID_FILE" ]; then
            echo "Bot is not running."
            exit 0
        fi
        PID=$(cat "$PID_FILE")
        if kill -0 "$PID" 2>/dev/null; then
            echo "Stopping bot (PID $PID)..."
            kill -INT "$PID"
            for _ in $(seq 1 10); do
                kill -0 "$PID" 2>/dev/null || break
                sleep 1
            done
            kill -TERM "$PID" 2>/dev/null || true
            echo "Stopped."
        else
            echo "Bot not running (stale PID)."
        fi
        rm -f "$PID_FILE"
        ;;

    status)
        if [ -f "$PID_FILE" ]; then
            PID=$(cat "$PID_FILE")
            if kill -0 "$PID" 2>/dev/null; then
                echo "Bot running (PID $PID)"
                echo "  Log: $LOG_FILE"
            else
                rm -f "$PID_FILE"
                echo "Bot is not running."
            fi
        else
            echo "Bot is not running."
        fi

        if [ -f "$WEB_PID_FILE" ]; then
            PID=$(cat "$WEB_PID_FILE")
            if kill -0 "$PID" 2>/dev/null; then
                echo "Web running (PID $PID) — http://localhost:3000"
            else
                rm -f "$WEB_PID_FILE"
                echo "Web is not running."
            fi
        else
            echo "Web is not running."
        fi
        ;;

    logs)
        if [ ! -f "$LOG_FILE" ]; then
            echo "No log file found."
            exit 1
        fi
        tail -f "$LOG_FILE"
        ;;

    once)
        if [ -z "$PY" ]; then
            echo "Error: python3 not found. Run: ./run.sh setup"
            exit 1
        fi
        "$PY" "$DIR/bot.py" --once
        ;;

    web-start)
        if [ -f "$WEB_PID_FILE" ]; then
            PID=$(cat "$WEB_PID_FILE")
            if kill -0 "$PID" 2>/dev/null; then
                echo "Web already running (PID $PID)."
                exit 1
            fi
            rm -f "$WEB_PID_FILE"
        fi

        [ -f "$WEB_LOG_FILE" ] && mv "$WEB_LOG_FILE" "${WEB_LOG_FILE}.prev"

        echo "Starting web dashboard..."
        cd "$DIR/web"
        nohup npm run start >> "$WEB_LOG_FILE" 2>&1 &
        echo $! > "$WEB_PID_FILE"
        sleep 3

        if kill -0 "$(cat "$WEB_PID_FILE")" 2>/dev/null; then
            echo "Web started (PID $(cat "$WEB_PID_FILE")) — http://localhost:3000"
        else
            echo "Web failed to start. Last 20 lines:"
            tail -20 "$WEB_LOG_FILE" 2>/dev/null || true
            rm -f "$WEB_PID_FILE"
            exit 1
        fi
        ;;

    web-stop)
        if [ ! -f "$WEB_PID_FILE" ]; then
            echo "Web is not running."
            exit 0
        fi
        PID=$(cat "$WEB_PID_FILE")
        if kill -0 "$PID" 2>/dev/null; then
            echo "Stopping web (PID $PID)..."
            kill "$PID"
            sleep 2
            kill -9 "$PID" 2>/dev/null || true
            echo "Stopped."
        else
            echo "Web not running (stale PID)."
        fi
        rm -f "$WEB_PID_FILE"
        ;;

    clean-db)
        if [ -z "$PY" ]; then
            echo "Error: python3 not found. Run: ./run.sh setup"
            exit 1
        fi
        echo "This will DELETE ALL signals from MongoDB."
        read -p "Are you sure? (y/N): " confirm
        if [ "$confirm" = "y" ] || [ "$confirm" = "Y" ]; then
            "$PY" -c "
from db import _get_db
db = _get_db()
if db is not None:
    result = db['signals'].delete_many({})
    print(f'Deleted {result.deleted_count} signals.')
else:
    print('Could not connect to MongoDB.')
"
        else
            echo "Cancelled."
        fi
        ;;

    db-stats)
        if [ -z "$PY" ]; then
            echo "Error: python3 not found. Run: ./run.sh setup"
            exit 1
        fi
        "$PY" -c "
from db import _get_db
db = _get_db()
if db is not None:
    col = db['signals']
    total = col.count_documents({})
    active = col.count_documents({'closed_at_time': None})
    closed = col.count_documents({'closed_at_time': {'\$ne': None}})
    print(f'Total signals: {total}')
    print(f'  Active: {active}')
    print(f'  Closed: {closed}')
    if closed > 0:
        pipeline = [
            {'\$match': {'closed_at_time': {'\$ne': None}}},
            {'\$project': {'pnl': {'\$multiply': [{'\$divide': [{'\$subtract': ['\$closed_at_price', '\$price_at_entry']}, '\$price_at_entry']}, 100]}}},
            {'\$group': {'_id': None, 'avg_pnl': {'\$avg': '\$pnl'}, 'wins': {'\$sum': {'\$cond': [{'\$gt': ['\$pnl', 0]}, 1, 0]}}, 'total': {'\$sum': 1}}}
        ]
        stats = list(col.aggregate(pipeline))
        if stats:
            s = stats[0]
            print(f'  Avg PnL: {s[\"avg_pnl\"]:+.2f}%')
            print(f'  Win rate: {s[\"wins\"]}/{s[\"total\"]} ({s[\"wins\"]/s[\"total\"]*100:.0f}%)')
else:
    print('Could not connect to MongoDB.')
"
        ;;

    *)
        echo "Usage: $(basename "$0") <command>"
        echo ""
        echo "Bot commands:"
        echo "  setup       Create venv, install deps, setup web"
        echo "  start       Start bot in background"
        echo "  stop        Stop bot"
        echo "  status      Check bot & web status"
        echo "  logs        Tail bot log"
        echo "  once        Run one scan cycle"
        echo ""
        echo "Web commands:"
        echo "  web-start   Start dashboard (port 3000)"
        echo "  web-stop    Stop dashboard"
        echo ""
        echo "Database commands:"
        echo "  clean-db    Delete all signals"
        echo "  db-stats    Show signal counts & PnL stats"
        ;;
esac
