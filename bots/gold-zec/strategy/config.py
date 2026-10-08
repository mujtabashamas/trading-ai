# ADX - Indicator input shared by the separate strategies.
ADX_PERIOD = 14
# Retained for the legacy regime helper; active instrument strategies define
# their own thresholds in zec.py and gold.py.
ADX_THRESHOLD = 25
ADX_TRENDING_ENTER = 25
ADX_TRENDING_EXIT = 20

# EMAs - Trend following
EMA_FAST = 8
EMA_SLOW = 21
EMA_TREND = 55

# MACD - Momentum confirmation (standard 12/26/9)
MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9

# Supertrend
SUPERTREND_PERIOD = 10
SUPERTREND_MULTIPLIER = 3.0

# Bollinger Bands (standard 20/2)
BB_PERIOD = 20
BB_STD_DEV = 2.0

# RSI (standard 14)
RSI_PERIOD = 14

# ATR - Dynamic stop loss
ATR_PERIOD = 14
ATR_MULTIPLIER = 2.0

# Volume indicator for ZEC Futures.
VOLUME_MA_PERIOD = 20

# Data
KLINE_LIMIT = 500

# ZEC short-timeframe confirmation uses an aligned higher timeframe.
ZEC_TREND_TF = {
    "5m": "1h",
    "15m": "4h",
}

# === Active trading pairs ===
TRADING_COINS = ["GOLD", "ZEC"]
COIN_TIMEFRAMES = {
    "ZEC": ["5m", "15m", "1h", "4h"],
    "GOLD": ["5m", "15m", "1h", "4h"],
}
TF_SCAN_INTERVALS = {"5m": 5, "15m": 5, "1h": 15, "4h": 60}

# === DB mapping: coin -> MongoDB database ===
# ZEC records feed the ZEC dashboard. Yahoo GC=F records stay isolated from flx:GOLD.
COIN_DB_MAP = {
    "GOLD": "gold-gc-signals",
    "ZEC": "binance-signals",
}
