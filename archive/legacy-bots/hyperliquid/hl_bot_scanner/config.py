import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env from the hl_bot_scanner directory
load_dotenv(Path(__file__).parent / ".env")

HL_API_URL = "https://api.hyperliquid.xyz/info"
HL_EXPLORER_URL = "https://api.hyperliquid.xyz/explorer"
MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = "hl-signals"
MONGO_COLLECTION = "zec_bots"
COIN = "ZEC"
BOT_SCORE_THRESHOLD = 40
