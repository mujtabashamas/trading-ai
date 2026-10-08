#!/usr/bin/env bash
# Clean all runtime files for a fresh start.
# Usage:
#   ./clean.sh          # interactive — asks for confirmation
#   ./clean.sh -y       # skip confirmation
#   ./clean.sh --dry    # show what would be deleted without deleting

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
LOG_DIR="$SCRIPT_DIR/logs"

DRY_RUN=0
AUTO_YES=0

for arg in "$@"; do
    case "$arg" in
        --dry|--dry-run) DRY_RUN=1 ;;
        -y|--yes)        AUTO_YES=1 ;;
        -h|--help)
            echo "Usage: $(basename "$0") [--dry] [-y]"
            echo ""
            echo "Cleans logs, state files, PID files, and trade CSVs for a fresh start."
            echo "Stops all running bots first."
            echo ""
            echo "Options:"
            echo "  --dry     Show what would be deleted without deleting"
            echo "  -y        Skip confirmation prompt"
            echo "  -h        Show this help"
            exit 0
            ;;
    esac
done

# Collect files to delete
files_to_delete=()

# 1. Paper state JSON files
for f in "$SCRIPT_DIR"/paper_state*.json; do
    [ -f "$f" ] && files_to_delete+=("$f")
done

# 2. PID files
for f in "$SCRIPT_DIR"/.bot.pid "$SCRIPT_DIR"/.paper_*.pid; do
    [ -f "$f" ] && files_to_delete+=("$f")
done

# 3. Log files (stdout logs, prev logs)
for f in "$LOG_DIR"/*.log "$LOG_DIR"/*.log.prev; do
    [ -f "$f" ] && files_to_delete+=("$f")
done

# 4. Trade CSV files
for f in "$LOG_DIR"/*.csv; do
    [ -f "$f" ] && files_to_delete+=("$f")
done

# 5. Signal log JSON files (if any)
for f in "$LOG_DIR"/*.json; do
    [ -f "$f" ] && files_to_delete+=("$f")
done

# 6. nohup output
for f in "$SCRIPT_DIR"/nohup.out; do
    [ -f "$f" ] && files_to_delete+=("$f")
done

if [ ${#files_to_delete[@]} -eq 0 ]; then
    echo "Nothing to clean. Already fresh."
    exit 0
fi

echo "Files to delete (${#files_to_delete[@]}):"
echo ""
for f in "${files_to_delete[@]}"; do
    size=$(du -sh "$f" 2>/dev/null | cut -f1)
    echo "  $size  ${f#$SCRIPT_DIR/}"
done
echo ""

if [ "$DRY_RUN" -eq 1 ]; then
    echo "(dry run — nothing deleted)"
    exit 0
fi

# Stop running bots before cleaning
running=0
if [ -f "$SCRIPT_DIR/.bot.pid" ] && kill -0 "$(cat "$SCRIPT_DIR/.bot.pid")" 2>/dev/null; then
    running=1
fi
for pf in "$SCRIPT_DIR"/.paper_*.pid; do
    [ -f "$pf" ] && kill -0 "$(cat "$pf")" 2>/dev/null && running=1
done

if [ "$running" -eq 1 ]; then
    echo "WARNING: Running bots detected. They will be stopped first."
    echo ""
fi

if [ "$AUTO_YES" -eq 0 ]; then
    printf "Proceed? [y/N] "
    read -r answer
    if [ "$answer" != "y" ] && [ "$answer" != "Y" ]; then
        echo "Aborted."
        exit 0
    fi
fi

# Stop bots if running
if [ "$running" -eq 1 ]; then
    echo "Stopping bots..."
    if [ -x "$SCRIPT_DIR/run_server.sh" ]; then
        "$SCRIPT_DIR/run_server.sh" stop 2>/dev/null || true
    else
        # Manual stop
        for pf in "$SCRIPT_DIR"/.bot.pid "$SCRIPT_DIR"/.paper_*.pid; do
            [ -f "$pf" ] || continue
            pid=$(cat "$pf")
            kill -INT "$pid" 2>/dev/null || true
        done
        sleep 2
    fi
fi

# Delete files
deleted=0
for f in "${files_to_delete[@]}"; do
    if [ -f "$f" ]; then
        rm -f "$f"
        deleted=$((deleted + 1))
    fi
done

echo "Deleted $deleted files. Fresh start ready."
