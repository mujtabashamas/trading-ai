"""Configuration loaded from .env file."""

import os
import logging
from pathlib import Path

# Load .env from project root
_env_path = Path(__file__).parent / ".env"
if _env_path.exists():
    with open(_env_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key, value = key.strip(), value.strip().strip("'\"")
            if key and key not in os.environ:
                os.environ[key] = value

# --- Core ---
NETWORKS = [n.strip() for n in os.getenv("NETWORKS", "solana").split(",") if n.strip()]
TIMEFRAME = os.getenv("TIMEFRAME", "4h")

# --- GeckoTerminal API ---
GECKO_API_KEY = os.getenv("GECKO_API_KEY", "")
MAX_CALLS_PER_MINUTE = int(os.getenv("MAX_CALLS_PER_MINUTE", "20"))
MAX_PAGES = int(os.getenv("MAX_PAGES", "10"))
MAX_CANDLES = int(os.getenv("MAX_CANDLES", "1000"))
MAX_TOKENS_TO_CHECK = int(os.getenv("MAX_TOKENS_TO_CHECK", "500"))

# --- Filters ---
def _int_or_none(key):
    v = os.getenv(key)
    return int(v) if v else None

MIN_TOKEN_AGE_HOURS = _int_or_none("FILTERS_MIN_TOKEN_AGE_HOURS")
MAX_TOKEN_AGE_HOURS = _int_or_none("FILTERS_MAX_TOKEN_AGE_HOURS")
MIN_MARKET_CAP_USD = _int_or_none("FILTERS_MIN_MARKET_CAP_USD")
MAX_MARKET_CAP_USD = _int_or_none("FILTERS_MAX_MARKET_CAP_USD")
MIN_LIQUIDITY_USD = _int_or_none("FILTERS_MIN_LIQUIDITY_USD")
MAX_LIQUIDITY_USD = _int_or_none("FILTERS_MAX_LIQUIDITY_USD")
MIN_24H_VOLUME_USD = _int_or_none("FILTERS_MIN_24H_VOLUME_USD")

# --- Risk management ---
STOP_LOSS_PCT = float(os.getenv("STOP_LOSS_PCT", "10"))        # Hard stop-loss: close if down X% from entry
TRAILING_STOP_PCT = float(os.getenv("TRAILING_STOP_PCT", "15"))  # Trailing stop: close if down X% from highest high

# --- Token blacklist (stablecoins, wrapped tokens) ---
BLACKLISTED_TOKENS = {
    # Stablecoins
    "USDT", "USDC", "BUSD", "DAI", "TUSD", "USDP", "GUSD", "FRAX", "LUSD",
    "sUSD", "crvUSD", "GHO", "PYUSD", "FDUSD", "USDe", "USDD", "UST", "USDJ",
    "DOLA", "MIM", "HAY", "CUSD", "SUSD", "USDB", "USD+",
    # Wrapped native tokens
    "WETH", "WBTC", "WBNB", "WSOL", "WMATIC", "WAVAX", "WBERA", "WFTM",
    "WCRO", "WROSE", "WONE", "WKAVA", "WMNT",
    # Liquid staking derivatives
    "stETH", "wstETH", "rETH", "cbETH", "stSOL", "mSOL", "jitoSOL", "bSOL",
    "swETH", "ankrETH", "sfrxETH",
    # Gold / commodity pegs
    "XAUt", "PAXG", "XAUT",
}

# --- Slack (set SLACK_ENABLED=true to activate) ---
SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL", "")
SLACK_ENABLED = os.getenv("SLACK_ENABLED", "false").lower() in ("true", "1", "t")

# --- MongoDB ---
MONGO_URI = os.getenv("MONGO_URI", "")
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "top-token-bot")

# --- Schedule (UTC times) ---
SCHEDULE_TIMES = os.getenv("SCHEDULE_TIMES", "00:01,04:01,08:01,12:01,16:01,20:01").split(",")

# --- Price monitoring interval (minutes) ---
# Check open positions between strategy scans for stop-loss/trailing stop
PRICE_CHECK_INTERVAL_MIN = int(os.getenv("PRICE_CHECK_INTERVAL_MIN", "60"))

# --- Logging ---
_debug = os.getenv("DEBUG", "false").lower() in ("true", "1", "t")
logging.basicConfig(
    level=logging.DEBUG if _debug else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("top-token-bot")
