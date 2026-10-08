import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = "hl-signals"
BOTS_COLLECTION = "zec_bots"
LAST_SEEN_COLLECTION = "zec_bot_last_seen"
WHALE_WALLETS_COLLECTION = "whale_wallets"
WHALE_TRADES_COLLECTION = "whale_trades"
SLACK_ENABLED = os.environ.get("SLACK_ENABLED", "false").lower() in ("true", "1")
SLACK_WEBHOOK_URL = os.environ.get("SLACK_WEBHOOK_URL", "") if SLACK_ENABLED else ""
SLACK_BOT_TOKEN = os.environ.get("SLACK_BOT_TOKEN", "") if SLACK_ENABLED else ""
SLACK_CHANNEL_ID = os.environ.get("SLACK_CHANNEL_ID", "") if SLACK_ENABLED else ""
CHECK_INTERVAL = int(os.environ.get("CHECK_INTERVAL", "300"))  # 5 minutes
COIN = "ZEC"
RATE_LIMIT_DELAY = 0.3

# Whale wallets to track across ALL coins (not just ZEC)
WHALE_WALLETS = [
    {
        "wallet": "0x0000000000000000000000000000000000000001",
        "label": "Whale Alpha",
        "bot_score": 52.2,
        "pattern_type": "momentum_dump",
    },
]
