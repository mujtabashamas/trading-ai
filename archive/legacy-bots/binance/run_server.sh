#!/usr/bin/env bash
# Binance Unified Bot — single process, BTC/ETH/SOL across 15m/1h/4h.
#
# Usage:
#   ./run_server.sh run      Start unified bot
#   ./run_server.sh stop     Stop unified bot
#   ./run_server.sh status   Show running status
#   ./run_server.sh logs     Tail live log
#   ./run_server.sh reset    Reset state and restart

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PID_FILE="$SCRIPT_DIR/.unified.pid"
LOG_DIR="$SCRIPT_DIR/logs"
LOG_FILE="$LOG_DIR/unified_stdout.log"

# Prefer virtualenv python
if [[ -x "$SCRIPT_DIR/.venv/bin/python" ]]; then
    PYTHON="$SCRIPT_DIR/.venv/bin/python"
elif [[ -x "$SCRIPT_DIR/../.venv/bin/python" ]]; then
    PYTHON="$SCRIPT_DIR/../.venv/bin/python"
else
    PYTHON="$(command -v python3)"
fi

mkdir -p "$LOG_DIR"

_is_running() {
    [[ -f "$PID_FILE" ]] || return 1
    local pid; pid=$(cat "$PID_FILE")
    kill -0 "$pid" 2>/dev/null && echo "$pid"
}

cmd_run() {
    local reset_flag="${1:-}"

    if pid=$(_is_running); then
        echo "Already running (PID $pid). Use stop first."
        exit 0
    fi

    [[ -f "$LOG_FILE" ]] && mv "$LOG_FILE" "${LOG_FILE}.prev"

    echo "Starting Binance unified bot (BTC/ETH/SOL — 15m/1h/4h)..."
    echo "Log: $LOG_FILE"

    cd "$SCRIPT_DIR"
    PYTHONUNBUFFERED=1 nohup "$PYTHON" unified_bot.py $reset_flag \
        >> "$LOG_FILE" 2>&1 &
    local pid=$!
    echo "$pid" > "$PID_FILE"

    sleep 2
    if kill -0 "$pid" 2>/dev/null; then
        echo "Started (PID $pid)."
    else
        echo "Failed to start. Last lines of log:"
        tail -20 "$LOG_FILE" 2>/dev/null || true
        rm -f "$PID_FILE"
        exit 1
    fi
}

cmd_stop() {
    local pid
    if ! pid=$(_is_running); then
        echo "Not running."
        rm -f "$PID_FILE"
        return 0
    fi
    echo "Stopping (PID $pid)..."
    kill -INT "$pid" 2>/dev/null || true
    for _ in $(seq 1 10); do
        kill -0 "$pid" 2>/dev/null || { rm -f "$PID_FILE"; echo "Stopped."; return 0; }
        sleep 1
    done
    kill -TERM "$pid" 2>/dev/null || true
    rm -f "$PID_FILE"
    echo "Terminated."
}

cmd_status() {
    local pid
    if pid=$(_is_running); then
        local uptime; uptime=$(ps -o etime= -p "$pid" 2>/dev/null | xargs)
        echo "Binance unified bot: running  PID=$pid  uptime=$uptime"
        echo "  Log: $LOG_FILE"
    else
        echo "Binance unified bot: not running"
    fi
}

cmd_logs() {
    if [[ ! -f "$LOG_FILE" ]]; then
        echo "No log file at $LOG_FILE"
        exit 1
    fi
    tail -f "$LOG_FILE"
}

case "${1:-}" in
    run)       cmd_run ;;
    reset)     cmd_run "--reset" ;;
    stop)      cmd_stop ;;
    status|ls) cmd_status ;;
    logs)      cmd_logs ;;
    *)
        echo "Usage: $(basename "$0") {run|reset|stop|status|logs}"
        exit 1
        ;;
esac
