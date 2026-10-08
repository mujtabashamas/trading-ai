TIMEFRAMES = ["1m", "5m", "15m", "30m", "1h", "4h", "1d"]

# Short timeframe classification — these use volatility window detection
SHORT_TIMEFRAMES = ["1m", "5m", "15m"]

# ADX - Regime detection (Wilder standard)
ADX_PERIOD = 14
ADX_THRESHOLD = 25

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

# RSI (standard 14, relaxed for commodities)
RSI_PERIOD = 14
RSI_OVERBOUGHT = 65
RSI_OVERSOLD = 35

# ATR - Dynamic stop loss
ATR_PERIOD = 14
ATR_MULTIPLIER = 2.0

# Volume filter
VOLUME_MA_PERIOD = 20
VOLUME_THRESHOLD = 1.0

# Data
KLINE_LIMIT = 200
BACKTEST_KLINE_LIMIT = 500

# Hyperliquid API
BASE_URL = "https://api.hyperliquid.xyz/info"

# Backtest
INITIAL_CAPITAL = 10000
POSITION_SIZE_PCT = 0.02   # 2% risk per trade
COMMISSION_PCT = 0.001     # 0.1% per trade

# ADX Hysteresis — reduces regime-change whipsaw
ADX_TRENDING_ENTER = 30
ADX_TRENDING_EXIT = 20

# Minimum signal strength to open a position
MIN_STRENGTH_TRENDING = 40
MIN_STRENGTH_RANGING = 20

# Cooldown after a losing trade
COOLDOWN_SCANS_AFTER_LOSS = 3

# 1-minute RSI confirmation gate
RSI_1M_BLOCK_OVERBOUGHT = 70
RSI_1M_BLOCK_OVERSOLD = 30
RSI_1M_KLINE_LIMIT = 50

# Take profit and trailing stop
TAKE_PROFIT_RR_RATIO = 3.0   # 3:1 R:R
TRAILING_STOP_ACTIVATION_ATR = 1.5
TRAILING_STOP_ATR_DISTANCE = 1.0
TIGHTENED_STOP_ATR_MULTIPLIER = 1.5

# === Volatility Window Detection (short TF) ===
VOL_ATR_RATIO_MIN = 1.3
VOL_VOLUME_RATIO_MIN = 1.2
VOL_CANDLE_BODY_MIN = 0.3

# Higher TF trend detection — which TF to check for trend direction
VOL_TREND_TF = {
    "1m": "15m",
    "5m": "1h",    # 5m entries use 1h for trend
    "15m": "4h",   # 15m entries use 4h for trend
}

# Risk management for volatility window trades
VOL_ATR_MULTIPLIER = 1.5
VOL_TAKE_PROFIT_RR = 2.0
VOL_POSITION_SIZE_PCT = 0.005
VOL_MIN_STRENGTH = 30
VOL_COOLDOWN_CANDLES = 4
VOL_REQUIRE_TRENDING = False   # allow short TF trades in any regime

# === Per-timeframe defaults for short TF volatility window ===
VOL_TF_DEFAULTS = {
    "1m": {
        "VOL_ATR_RATIO_MIN": 1.5,
        "VOL_VOLUME_RATIO_MIN": 1.5,
        "VOL_CANDLE_BODY_MIN": 0.4,
        "VOL_ATR_MULTIPLIER": 1.0,
        "VOL_TAKE_PROFIT_RR": 1.5,
        "VOL_POSITION_SIZE_PCT": 0.003,
        "VOL_COOLDOWN_CANDLES": 10,
    },
    "5m": {
        "VOL_COOLDOWN_CANDLES": 4,
    },
    "15m": {
        "VOL_COOLDOWN_CANDLES": 4,
    },
}

# === Higher TF trend filter (short TF entries) ===
TREND_FILTER_MIN_GAP_PCT = 0.3

# Anti-whipsaw: minimum candles held before SIGNAL_REVERSE can trigger
MIN_HOLD_BEFORE_REVERSE = 3

# Cooldown after a losing trade (candles to skip)
LOSS_COOLDOWN_CANDLES = 2

# Minimum confirmations for trending signals (EMA cross required,
# then need N of 3: MACD, EMA55, Supertrend)
MIN_CONFIRMS_TRENDING = 2

# === Per-coin optimized parameters ===
COIN_PARAMS = {
    "flx:GOLD": {
        "ATR_MULTIPLIER": 2.0,
        "ADX_THRESHOLD": 25,
        # Gold moves slower — wider vol thresholds
        "VOL_ATR_RATIO_MIN": 1.4,
        "VOL_VOLUME_RATIO_MIN": 1.3,
        "VOL_ATR_MULTIPLIER": 2.0,
        "VOL_TAKE_PROFIT_RR": 2.5,
    },
    "flx:SILVER": {
        "ATR_MULTIPLIER": 1.5,
        "ADX_THRESHOLD": 20,
        # Silver more volatile — tighter thresholds
        "VOL_ATR_RATIO_MIN": 1.2,
        "VOL_ATR_MULTIPLIER": 1.5,
        "VOL_TAKE_PROFIT_RR": 2.0,
    },
}

# === Active trading pairs ===
TRADING_COINS = ["flx:GOLD", "flx:SILVER"]
TRADING_TIMEFRAMES = ["5m", "15m", "1h", "4h"]
TF_SCAN_INTERVALS = {"5m": 5, "15m": 5, "1h": 15, "4h": 60}

TRADING_PAIRS = {
    (coin, tf): {"scan_interval_min": TF_SCAN_INTERVALS[tf], "capital": 1000}
    for coin in TRADING_COINS for tf in TRADING_TIMEFRAMES
}


def get_coin_param(coin, param, timeframe=None):
    """Get a parameter with resolution: TF_OVERRIDES[tf] > COIN_PARAMS[coin] > VOL_TF_DEFAULTS[tf] > globals()."""
    # Preserve flx: prefix for lookup
    coin_key = coin if coin and coin.startswith("flx:") else (coin.upper() if coin else "")
    coin_cfg = COIN_PARAMS.get(coin_key, {}) if coin else {}
    if timeframe and "TF_OVERRIDES" in coin_cfg:
        tf_cfg = coin_cfg["TF_OVERRIDES"].get(timeframe, {})
        if param in tf_cfg:
            return tf_cfg[param]
    if param in coin_cfg:
        return coin_cfg[param]
    if timeframe:
        tf_defaults = VOL_TF_DEFAULTS.get(timeframe, {})
        if param in tf_defaults:
            return tf_defaults[param]
    return globals()[param]
