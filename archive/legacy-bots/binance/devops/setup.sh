#!/usr/bin/env bash
# Setup script for binance-signal-generator on a fresh server.
# Tested on: Ubuntu 22.04+, Debian 12+
#
# Usage:
#   curl -sSL <raw-url>/devops/setup.sh | bash
#   # or after cloning:
#   cd binance-signal-generator && bash devops/setup.sh
#
# What it does:
#   1. Installs system packages (python3, pip, git)
#   2. Creates a Python venv and installs pip dependencies
#   3. Makes scripts executable
#   4. Creates a systemd service for the signal bot
#   5. Creates a systemd service for the paper trader
#   6. Prints next-steps instructions

set -euo pipefail

# ---------- Config -----------------------------------------------------------

APP_NAME="binance-signal-generator"
APP_USER="${APP_USER:-$(whoami)}"
PYTHON_MIN="3.10"

# Resolve project root (parent of devops/)
if [ -f "devops/setup.sh" ]; then
    PROJECT_DIR="$(pwd)"
elif [ -f "setup.sh" ] && [ -d "../adaptive_strategy" ]; then
    PROJECT_DIR="$(cd .. && pwd)"
else
    echo "Error: run this script from the project root or devops/ directory."
    exit 1
fi

VENV_DIR="$PROJECT_DIR/.venv"
LOG_DIR="$PROJECT_DIR/logs"

# ---------- Helpers ----------------------------------------------------------

info()  { echo -e "\033[1;34m[INFO]\033[0m  $*"; }
ok()    { echo -e "\033[1;32m[OK]\033[0m    $*"; }
warn()  { echo -e "\033[1;33m[WARN]\033[0m  $*"; }
fail()  { echo -e "\033[1;31m[FAIL]\033[0m  $*"; exit 1; }

check_python_version() {
    local py="$1"
    local ver
    ver=$("$py" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>/dev/null || echo "0.0")
    local major minor req_major req_minor
    major=$(echo "$ver" | cut -d. -f1)
    minor=$(echo "$ver" | cut -d. -f2)
    req_major=$(echo "$PYTHON_MIN" | cut -d. -f1)
    req_minor=$(echo "$PYTHON_MIN" | cut -d. -f2)
    if [ "$major" -gt "$req_major" ] 2>/dev/null; then return 0; fi
    if [ "$major" -eq "$req_major" ] && [ "$minor" -ge "$req_minor" ] 2>/dev/null; then return 0; fi
    return 1
}

# ---------- 1. System packages -----------------------------------------------

info "Installing system packages..."

if command -v apt-get &>/dev/null; then
    sudo apt-get update -qq
    sudo apt-get install -y -qq python3 python3-pip python3-venv git curl
    ok "apt packages installed"
elif command -v dnf &>/dev/null; then
    sudo dnf install -y python3 python3-pip git curl
    ok "dnf packages installed"
elif command -v yum &>/dev/null; then
    sudo yum install -y python3 python3-pip git curl
    ok "yum packages installed"
elif command -v brew &>/dev/null; then
    brew install python3 git curl 2>/dev/null || true
    ok "brew packages installed"
else
    warn "Unknown package manager — skipping system install."
    warn "Make sure python3 (>=$PYTHON_MIN), pip, and git are available."
fi

# ---------- 2. Verify Python -------------------------------------------------

PYTHON=""
for candidate in python3.13 python3.12 python3.11 python3.10 python3; do
    if command -v "$candidate" &>/dev/null && check_python_version "$candidate"; then
        PYTHON="$(command -v "$candidate")"
        break
    fi
done

if [ -z "$PYTHON" ]; then
    fail "Python >=$PYTHON_MIN not found. Install it and re-run."
fi

PY_VER=$("$PYTHON" --version)
ok "Using $PY_VER ($PYTHON)"

# ---------- 3. Virtual environment + pip deps --------------------------------

info "Setting up Python venv at $VENV_DIR ..."

"$PYTHON" -m venv "$VENV_DIR"
source "$VENV_DIR/bin/activate"

pip install --upgrade pip -q
pip install -r "$PROJECT_DIR/requirements.txt" -q

ok "Python dependencies installed"

# ---------- 4. Directory setup -----------------------------------------------

mkdir -p "$LOG_DIR"
chmod +x "$PROJECT_DIR/run_server.sh"

ok "Logs dir ready, scripts executable"

# ---------- 5. Systemd services (Linux only) ---------------------------------

if [ "$(uname)" = "Linux" ] && command -v systemctl &>/dev/null; then
    info "Creating systemd services..."

    VENV_PYTHON="$VENV_DIR/bin/python3"

    # --- Signal bot service ---
    sudo tee /etc/systemd/system/signal-bot.service > /dev/null <<UNIT
[Unit]
Description=Binance Signal Bot
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$APP_USER
WorkingDirectory=$PROJECT_DIR
ExecStart=$VENV_PYTHON $PROJECT_DIR/bot.py ZEC SOL ETH --interval 1 --log-dir $LOG_DIR
Restart=on-failure
RestartSec=30
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
UNIT

    # --- Paper trader service ---
    sudo tee /etc/systemd/system/paper-trader.service > /dev/null <<UNIT
[Unit]
Description=Binance Paper Trader
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$APP_USER
WorkingDirectory=$PROJECT_DIR
ExecStart=$VENV_PYTHON $PROJECT_DIR/paper_trader.py ZEC SOL ETH --timeframe 1h --interval 15 --log-dir $LOG_DIR
Restart=on-failure
RestartSec=30
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
UNIT

    sudo systemctl daemon-reload
    ok "systemd services created: signal-bot, paper-trader"
else
    warn "Not Linux or no systemd — skipping service install."
    warn "Use run_server.sh to manage processes manually."
fi

# ---------- 6. Summary -------------------------------------------------------

echo ""
echo "============================================"
echo "  Setup complete!"
echo "============================================"
echo ""
echo "  Project:  $PROJECT_DIR"
echo "  Venv:     $VENV_DIR"
echo "  Python:   $PY_VER"
echo "  Logs:     $LOG_DIR/"
echo ""
echo "  Quick start (manual):"
echo "    source $VENV_DIR/bin/activate"
echo "    python3 bot.py ZEC SOL ETH --interval 1"
echo "    python3 paper_trader.py ZEC --timeframe 1h --interval 15"
echo ""
echo "  Quick start (run_server.sh):"
echo "    ./run_server.sh start ZEC SOL ETH --interval 1"
echo "    ./run_server.sh paper ZEC --timeframe 1h --interval 15"
echo "    ./run_server.sh paper SOL --timeframe 1h --interval 15"
echo "    ./run_server.sh paper ETH --timeframe 4h --interval 60"
echo "    ./run_server.sh paper-all ZEC   # all 4 TFs at once"
echo ""

if [ "$(uname)" = "Linux" ] && command -v systemctl &>/dev/null; then
    echo "  Systemd (edit coins/args in service files first):"
    echo "    sudo systemctl enable --now signal-bot"
    echo "    sudo systemctl enable --now paper-trader"
    echo "    journalctl -u signal-bot -f"
    echo "    journalctl -u paper-trader -f"
    echo ""
    echo "  Edit service configs:"
    echo "    sudo systemctl edit signal-bot    # override ExecStart"
    echo "    sudo systemctl edit paper-trader"
    echo ""
fi

echo "  Run tests:"
echo "    source $VENV_DIR/bin/activate"
echo "    pip install pytest"
echo "    pytest tests/ -v"
echo ""
