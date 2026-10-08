#!/usr/bin/env bash
# Server runner for the signal bot.
# Usage:
#   ./run_server.sh start BTC ETH --interval 5
#   ./run_server.sh stop
#   ./run_server.sh status
#   ./run_server.sh score --lookahead 10

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PID_FILE="$SCRIPT_DIR/.bot.pid"
COLLECTOR_PID_FILE="$SCRIPT_DIR/.collector.pid"
LOG_DIR="$SCRIPT_DIR/logs"
STDOUT_LOG="$LOG_DIR/bot_stdout.log"
COLLECTOR_LOG="$LOG_DIR/collector_stdout.log"

# Find python3 binary (prefer .venv if available)
if [ -x "$SCRIPT_DIR/.venv/bin/python" ]; then
    PYTHON="$SCRIPT_DIR/.venv/bin/python"
else
    PYTHON="$(command -v python3 2>/dev/null || true)"
fi
if [ -z "$PYTHON" ]; then
    echo "Error: python3 not found in PATH."
    exit 1
fi

mkdir -p "$LOG_DIR"

usage() {
    cat <<EOF
Usage: $(basename "$0") <command> [args...]

Commands:
  start <coins...> [--interval N] [--timeframes TF...]
      Start the bot in the background.
      Example: ./run_server.sh start BTC ETH --interval 5

  stop [bot|TF]
      No arg: stop ALL (signal bot + all paper traders).
      "bot": stop only the signal bot.
      TF (e.g. 1h): stop only that paper trader.

  status / ls
      Show all running bots with PID, type, and uptime.

  score [--lookahead N] [--coins COIN...]
      Run the scorer against accumulated logs.

  logs [bot|TF]
      No arg: tail ALL running bot logs.
      "bot": tail only signal bot log.
      TF (e.g. 1h): tail only that paper trader log.

  paper <coins...> [--timeframe TF] [--interval N] [--capital N]
      Start paper trader in the background (one per timeframe).
      Example: ./run_server.sh paper ZEC --timeframe 1h --interval 5
      Example: ./run_server.sh paper ZEC --timeframe 4h --interval 5

  paper-stop [TF]
      No arg: stop ALL paper traders.
      TF (e.g. 4h): stop only that paper trader.

  paper-status [TF]
      No arg: show all paper trader instances.
      TF: show specific instance.

  paper-all <coins...> [--capital N]
      Launch paper traders for 5m, 15m, 1h, 4h with recommended intervals.
      Example: ./run_server.sh paper-all ZEC --capital 1000

  paper-logs [TF]
      No arg: tail ALL paper trader logs.
      TF (e.g. 1h): tail only that paper trader log.

  stats [all|bot|paper|data|TF]
      Show analytics and summary for bots.
      No arg / "all": signal bot + all paper traders.
      "bot": signal bot only (log analysis).
      "paper": all paper traders.
      "data": collector data summary and volatility snapshot.
      TF (e.g. 1h): specific paper trader.

  clean [--dry] [-y]
      Delete all logs, state files, PIDs, CSVs for a fresh start.
      Stops running bots first. Use --dry to preview.

Notes:
  - Coins are bare symbols for Hyperliquid: BTC, ETH, SOL (not BTCUSDT)
  - The first argument MUST be a command (start/stop/status/score/logs)
  - Bot stdout is written to: $STDOUT_LOG
EOF
}

# --- Shared helpers ---

# Gracefully stop a process by PID file. Args: pid_file label
_stop_one() {
    local pid_file="$1"
    local label="$2"

    if [ ! -f "$pid_file" ]; then
        return 1
    fi

    local pid
    pid=$(cat "$pid_file")
    if ! kill -0 "$pid" 2>/dev/null; then
        echo "$label: not running (stale PID $pid). Cleaning up."
        rm -f "$pid_file"
        return 0
    fi

    echo "$label: sending SIGINT (PID $pid)..."
    kill -INT "$pid"

    for _ in $(seq 1 10); do
        if ! kill -0 "$pid" 2>/dev/null; then
            echo "$label: stopped gracefully."
            rm -f "$pid_file"
            return 0
        fi
        sleep 1
    done

    echo "$label: forcing SIGTERM..."
    kill -TERM "$pid" 2>/dev/null || true
    sleep 1
    rm -f "$pid_file"
    echo "$label: terminated."
}

# List all running paper trader timeframes
_list_paper_tfs() {
    for pf in "$SCRIPT_DIR"/.paper_*.pid; do
        [ -f "$pf" ] || continue
        local tf_name
        tf_name=$(basename "$pf" | sed 's/^\.paper_//;s/\.pid$//')
        local pid
        pid=$(cat "$pf")
        if kill -0 "$pid" 2>/dev/null; then
            echo "$tf_name"
        else
            rm -f "$pf"
        fi
    done
}

# Auto-start collector if not already running
_ensure_collector() {
    if [ -f "$COLLECTOR_PID_FILE" ]; then
        local pid
        pid=$(cat "$COLLECTOR_PID_FILE")
        if kill -0 "$pid" 2>/dev/null; then
            return 0  # already running
        fi
        rm -f "$COLLECTOR_PID_FILE"
    fi
    echo "Auto-starting data collector..."
    cmd_collect
}

# --- Signal bot commands ---

cmd_start() {
    if [ $# -eq 0 ]; then
        echo "Error: at least one coin symbol required."
        echo "  ./run_server.sh start BTC ETH"
        exit 1
    fi

    # Clean up stale PID
    if [ -f "$PID_FILE" ]; then
        OLD_PID=$(cat "$PID_FILE")
        if kill -0 "$OLD_PID" 2>/dev/null; then
            echo "Bot already running (PID $OLD_PID). Stop it first."
            exit 1
        else
            echo "Removing stale PID file."
            rm -f "$PID_FILE"
        fi
    fi

    # Rotate stdout log if it exists (keep old as .prev)
    if [ -f "$STDOUT_LOG" ]; then
        mv "$STDOUT_LOG" "${STDOUT_LOG}.prev"
    fi

    echo "Starting bot with: $PYTHON $SCRIPT_DIR/bot.py $* --log-dir $LOG_DIR"
    echo "Stdout log: $STDOUT_LOG"

    PYTHONUNBUFFERED=1 nohup "$PYTHON" "$SCRIPT_DIR/bot.py" "$@" --log-dir "$LOG_DIR" >> "$STDOUT_LOG" 2>&1 &
    BOT_PID=$!
    echo "$BOT_PID" > "$PID_FILE"

    # Wait briefly and check the process is alive
    sleep 2
    if kill -0 "$BOT_PID" 2>/dev/null; then
        echo "Bot started (PID $BOT_PID)."
        _ensure_collector
    else
        echo "Bot failed to start. Last 20 lines of stdout log:"
        echo "---"
        tail -20 "$STDOUT_LOG" 2>/dev/null || true
        echo "---"
        rm -f "$PID_FILE"
        exit 1
    fi
}

cmd_stop() {
    local target="${1:-all}"

    if [ "$target" = "all" ]; then
        # Stop signal bot
        _stop_one "$PID_FILE" "Signal bot" || true
        # Stop all paper traders
        for pf in "$SCRIPT_DIR"/.paper_*.pid; do
            [ -f "$pf" ] || continue
            local tf_name
            tf_name=$(basename "$pf" | sed 's/^\.paper_//;s/\.pid$//')
            _stop_one "$pf" "Paper trader ($tf_name)"
        done
        # Stop collector
        _stop_one "$COLLECTOR_PID_FILE" "Collector" || true
        echo "All bots stopped."
    elif [ "$target" = "bot" ] || [ "$target" = "signal" ]; then
        _stop_one "$PID_FILE" "Signal bot" || echo "Signal bot is not running."
    else
        # Treat as timeframe for paper trader
        local ppid_file
        ppid_file=$(_paper_pid_file "$target")
        _stop_one "$ppid_file" "Paper trader ($target)" || echo "Paper trader ($target) is not running."
    fi
}

cmd_status() {
    local found=0

    # Signal bot
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        if kill -0 "$PID" 2>/dev/null; then
            found=1
            START_TIME=$(ps -p "$PID" -o lstart= 2>/dev/null || echo "unknown")
            echo "Signal bot: running (PID $PID)"
            echo "  Started: $START_TIME"
            echo "  Stdout:  $STDOUT_LOG"
        else
            rm -f "$PID_FILE"
        fi
    fi

    # Collector
    if [ -f "$COLLECTOR_PID_FILE" ]; then
        PID=$(cat "$COLLECTOR_PID_FILE")
        if kill -0 "$PID" 2>/dev/null; then
            found=1
            START_TIME=$(ps -p "$PID" -o lstart= 2>/dev/null || echo "unknown")
            echo "Collector: running (PID $PID)"
            echo "  Started: $START_TIME"
            echo "  Stdout:  $COLLECTOR_LOG"
        else
            rm -f "$COLLECTOR_PID_FILE"
        fi
    fi

    # Paper traders
    for pf in "$SCRIPT_DIR"/.paper_*.pid; do
        [ -f "$pf" ] || continue
        local tf_name
        tf_name=$(basename "$pf" | sed 's/^\.paper_//;s/\.pid$//')
        PID=$(cat "$pf")
        if kill -0 "$PID" 2>/dev/null; then
            found=1
            START_TIME=$(ps -p "$PID" -o lstart= 2>/dev/null || echo "unknown")
            echo "Paper trader ($tf_name): running (PID $PID)"
            echo "  Started: $START_TIME"
            echo "  Stdout:  $(_paper_stdout_log "$tf_name")"
        else
            rm -f "$pf"
        fi
    done

    if [ "$found" -eq 0 ]; then
        echo "No bots running."
    fi
}

cmd_score() {
    echo "Running scorer..."
    "$PYTHON" "$SCRIPT_DIR/scorer.py" --log-dir "$LOG_DIR" "$@"
}

cmd_logs() {
    local target="${1:-all}"

    if [ "$target" = "all" ]; then
        # Collect all existing log files
        local log_files=()
        if [ -f "$STDOUT_LOG" ]; then
            log_files+=("$STDOUT_LOG")
        fi
        for pf in "$SCRIPT_DIR"/.paper_*.pid; do
            [ -f "$pf" ] || continue
            local tf_name
            tf_name=$(basename "$pf" | sed 's/^\.paper_//;s/\.pid$//')
            local plog
            plog=$(_paper_stdout_log "$tf_name")
            if [ -f "$plog" ]; then
                log_files+=("$plog")
            fi
        done
        if [ ${#log_files[@]} -eq 0 ]; then
            echo "No log files found."
            exit 1
        fi
        tail -f "${log_files[@]}"
    elif [ "$target" = "bot" ] || [ "$target" = "signal" ]; then
        if [ ! -f "$STDOUT_LOG" ]; then
            echo "No signal bot log found at $STDOUT_LOG"
            exit 1
        fi
        tail -f "$STDOUT_LOG"
    else
        # Treat as timeframe for paper trader
        local plog
        plog=$(_paper_stdout_log "$target")
        if [ ! -f "$plog" ]; then
            echo "No paper trader ($target) log found at $plog"
            exit 1
        fi
        tail -f "$plog"
    fi
}

# Extract --timeframe value from args (default: 1h)
_extract_tf() {
    local tf="1h"
    local prev=""
    for arg in "$@"; do
        if [ "$prev" = "--timeframe" ]; then
            tf="$arg"
            break
        fi
        prev="$arg"
    done
    echo "$tf"
}

# Per-timeframe file paths
_paper_pid_file()    { echo "$SCRIPT_DIR/.paper_${1}.pid"; }
_paper_state_file()  { echo "$SCRIPT_DIR/paper_state_${1}.json"; }
_paper_stdout_log()  { echo "$LOG_DIR/paper_${1}_stdout.log"; }

cmd_paper() {
    if [ $# -eq 0 ]; then
        echo "Error: at least one coin symbol required."
        echo "  ./run_server.sh paper BTC ETH --timeframe 1h"
        exit 1
    fi

    local TF
    TF=$(_extract_tf "$@")
    local PPID_FILE
    PPID_FILE=$(_paper_pid_file "$TF")
    local PSTATE
    PSTATE=$(_paper_state_file "$TF")
    local PLOG
    PLOG=$(_paper_stdout_log "$TF")

    # Clean up stale PID
    if [ -f "$PPID_FILE" ]; then
        OLD_PID=$(cat "$PPID_FILE")
        if kill -0 "$OLD_PID" 2>/dev/null; then
            echo "Paper trader ($TF) already running (PID $OLD_PID). Stop it first."
            exit 1
        else
            echo "Removing stale PID file."
            rm -f "$PPID_FILE"
        fi
    fi

    # Rotate stdout log if it exists
    if [ -f "$PLOG" ]; then
        mv "$PLOG" "${PLOG}.prev"
    fi

    echo "Starting paper trader ($TF) with: $PYTHON $SCRIPT_DIR/paper_trader.py $* --state-file $PSTATE --log-dir $LOG_DIR"
    echo "Stdout log: $PLOG"

    PYTHONUNBUFFERED=1 nohup "$PYTHON" "$SCRIPT_DIR/paper_trader.py" "$@" --state-file "$PSTATE" --log-dir "$LOG_DIR" >> "$PLOG" 2>&1 &
    PAPER_PID=$!
    echo "$PAPER_PID" > "$PPID_FILE"

    sleep 2
    if kill -0 "$PAPER_PID" 2>/dev/null; then
        echo "Paper trader ($TF) started (PID $PAPER_PID)."
        _ensure_collector
    else
        echo "Paper trader ($TF) failed to start. Last 20 lines of stdout log:"
        echo "---"
        tail -20 "$PLOG" 2>/dev/null || true
        echo "---"
        rm -f "$PPID_FILE"
        exit 1
    fi
}

cmd_paper_stop() {
    local TF="${1:-}"

    if [ -z "$TF" ]; then
        # Stop ALL paper traders
        local found=0
        for pf in "$SCRIPT_DIR"/.paper_*.pid; do
            [ -f "$pf" ] || continue
            found=1
            local tf_name
            tf_name=$(basename "$pf" | sed 's/^\.paper_//;s/\.pid$//')
            _stop_one "$pf" "Paper trader ($tf_name)"
        done
        if [ "$found" -eq 0 ]; then
            echo "No paper traders running."
        fi
    else
        # Stop specific timeframe
        local ppid_file
        ppid_file=$(_paper_pid_file "$TF")
        _stop_one "$ppid_file" "Paper trader ($TF)" || echo "Paper trader ($TF) is not running."
    fi
}

cmd_paper_status() {
    local TF="${1:-}"
    if [ -n "$TF" ]; then
        # Show status of specific timeframe
        local PPID_FILE
        PPID_FILE=$(_paper_pid_file "$TF")
        if [ ! -f "$PPID_FILE" ]; then
            echo "Paper trader ($TF) is not running (no PID file)."
            return
        fi
        PID=$(cat "$PPID_FILE")
        if ! kill -0 "$PID" 2>/dev/null; then
            echo "Paper trader ($TF) is not running (stale PID $PID). Cleaning up."
            rm -f "$PPID_FILE"
            return
        fi
        START_TIME=$(ps -p "$PID" -o lstart= 2>/dev/null || echo "unknown")
        echo "Paper trader ($TF) is running."
        echo "  PID:       $PID"
        echo "  Started:   $START_TIME"
        echo "  Stdout:    $(_paper_stdout_log "$TF")"
    else
        # Show all instances
        local found=0
        for pf in "$SCRIPT_DIR"/.paper_*.pid; do
            [ -f "$pf" ] || continue
            local tf_name
            tf_name=$(basename "$pf" | sed 's/^\.paper_//;s/\.pid$//')
            PID=$(cat "$pf")
            if kill -0 "$PID" 2>/dev/null; then
                found=1
                START_TIME=$(ps -p "$PID" -o lstart= 2>/dev/null || echo "unknown")
                echo "Paper trader ($tf_name): running (PID $PID, started $START_TIME)"
            else
                rm -f "$pf"
            fi
        done
        if [ "$found" -eq 0 ]; then
            echo "No paper traders running."
        fi
    fi
}

cmd_paper_logs() {
    local TF="${1:-}"

    if [ -z "$TF" ]; then
        # Tail ALL paper trader logs
        local log_files=()
        for pf in "$SCRIPT_DIR"/.paper_*.pid; do
            [ -f "$pf" ] || continue
            local tf_name
            tf_name=$(basename "$pf" | sed 's/^\.paper_//;s/\.pid$//')
            local plog
            plog=$(_paper_stdout_log "$tf_name")
            if [ -f "$plog" ]; then
                log_files+=("$plog")
            fi
        done
        if [ ${#log_files[@]} -eq 0 ]; then
            echo "No paper trader logs found."
            exit 1
        fi
        tail -f "${log_files[@]}"
    else
        # Tail specific timeframe
        local plog
        plog=$(_paper_stdout_log "$TF")
        if [ ! -f "$plog" ]; then
            echo "No paper trader ($TF) log found at $plog"
            exit 1
        fi
        tail -f "$plog"
    fi
}

cmd_run_all() {
    # Launch signal bot + paper traders for Gold and Silver (Felix HIP-3 perps)
    echo "=== Starting Hyperliquid Gold/Silver Trading Suite ==="

    # 1. Signal bot: scan 1h and 4h every 5 minutes
    echo ""
    echo "--- Signal Bot ---"
    cmd_start flx:GOLD flx:SILVER --interval 5 --timeframes 1h 4h

    sleep 2

    # 2. Paper traders
    echo ""
    echo "--- Paper Traders ---"
    cmd_paper flx:GOLD flx:SILVER --timeframe 1h --interval 15
    sleep 1
    cmd_paper flx:GOLD flx:SILVER --timeframe 4h --interval 60

    echo ""
    echo "=== All bots launched. Use './run_server.sh status' to check. ==="
}

cmd_paper_all() {
    if [ $# -eq 0 ]; then
        echo "Error: at least one coin symbol required."
        echo "  ./run_server.sh paper-all ZEC --capital 1000"
        exit 1
    fi

    # Extract coins (non-flag args) and pass-through flags (--capital etc.)
    local coins=()
    local extra_flags=()
    local skip_next=0
    for arg in "$@"; do
        if [ "$skip_next" -eq 1 ]; then
            extra_flags+=("$arg")
            skip_next=0
            continue
        fi
        case "$arg" in
            --capital|--log-dir|--state-file)
                extra_flags+=("$arg")
                skip_next=1
                ;;
            --reset)
                extra_flags+=("$arg")
                ;;
            --*)
                # Skip unknown flags
                extra_flags+=("$arg")
                skip_next=1
                ;;
            *)
                coins+=("$arg")
                ;;
        esac
    done

    if [ ${#coins[@]} -eq 0 ]; then
        echo "Error: at least one coin symbol required."
        exit 1
    fi

    # TF -> interval mapping (minutes)
    local tfs=("5m" "15m" "1h" "4h")
    local intervals=("5" "5" "15" "60")

    for i in "${!tfs[@]}"; do
        local tf="${tfs[$i]}"
        local interval="${intervals[$i]}"
        echo "Launching paper trader: ${coins[*]} --timeframe $tf --interval $interval ${extra_flags[*]}"
        cmd_paper "${coins[@]}" --timeframe "$tf" --interval "$interval" "${extra_flags[@]}"
        sleep 1  # stagger launches
    done

    echo ""
    echo "All paper traders launched. Use './run_server.sh paper-status' to check."
}

# --- Internal: background data collector ---

cmd_collect() {
    # Clean up stale PID
    if [ -f "$COLLECTOR_PID_FILE" ]; then
        OLD_PID=$(cat "$COLLECTOR_PID_FILE")
        if kill -0 "$OLD_PID" 2>/dev/null; then
            echo "Collector already running (PID $OLD_PID). Stop it first."
            exit 1
        else
            echo "Removing stale PID file."
            rm -f "$COLLECTOR_PID_FILE"
        fi
    fi

    # Rotate stdout log if it exists
    if [ -f "$COLLECTOR_LOG" ]; then
        mv "$COLLECTOR_LOG" "${COLLECTOR_LOG}.prev"
    fi

    echo "Starting collector with: $PYTHON $SCRIPT_DIR/collector.py $* --log-dir $LOG_DIR"
    echo "Stdout log: $COLLECTOR_LOG"

    PYTHONUNBUFFERED=1 nohup "$PYTHON" "$SCRIPT_DIR/collector.py" "$@" --log-dir "$LOG_DIR" >> "$COLLECTOR_LOG" 2>&1 &
    COLLECTOR_PID=$!
    echo "$COLLECTOR_PID" > "$COLLECTOR_PID_FILE"

    sleep 2
    if kill -0 "$COLLECTOR_PID" 2>/dev/null; then
        echo "Collector started (PID $COLLECTOR_PID)."
    else
        echo "Collector failed to start. Last 20 lines of stdout log:"
        echo "---"
        tail -20 "$COLLECTOR_LOG" 2>/dev/null || true
        echo "---"
        rm -f "$COLLECTOR_PID_FILE"
        exit 1
    fi
}

# --- Main dispatch ---

COMMAND="${1:-}"

case "$COMMAND" in
    start)
        shift
        cmd_start "$@"
        ;;
    stop)
        shift
        cmd_stop "$@"
        ;;
    status|ls)
        cmd_status
        ;;
    score)
        shift
        cmd_score "$@"
        ;;
    logs)
        shift
        cmd_logs "$@"
        ;;
    paper)
        shift
        cmd_paper "$@"
        ;;
    run-all)
        shift
        cmd_run_all "$@"
        ;;
    paper-all)
        shift
        cmd_paper_all "$@"
        ;;
    paper-stop)
        shift
        cmd_paper_stop "$@"
        ;;
    paper-status)
        shift
        cmd_paper_status "$@"
        ;;
    paper-logs)
        shift
        cmd_paper_logs "$@"
        ;;
    stats|analytics|summary)
        shift
        "$PYTHON" "$SCRIPT_DIR/stats.py" --log-dir "$LOG_DIR" --script-dir "$SCRIPT_DIR" "$@"
        ;;
    clean)
        shift
        "$SCRIPT_DIR/clean.sh" "$@"
        ;;
    -h|--help|help)
        usage
        ;;
    *)
        usage
        exit 1
        ;;
esac
