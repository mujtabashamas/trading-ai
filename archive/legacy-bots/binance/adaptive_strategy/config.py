TIMEFRAMES = ["1m", "5m", "15m", "30m", "1h", "4h", "1d"]

# Short timeframe classification — these use volatility window detection
SHORT_TIMEFRAMES = ["1m", "5m", "15m"]

# ADX - Regime detection (Wilder standard)
ADX_PERIOD = 14
ADX_THRESHOLD = 30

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

# RSI (standard 14, classic 30/70)
RSI_PERIOD = 14
RSI_OVERBOUGHT = 65
RSI_OVERSOLD = 35

# ATR - Dynamic stop loss
ATR_PERIOD = 14
ATR_MULTIPLIER = 2.0   # default — overridden per-coin via COIN_PARAMS

# Volume filter
VOLUME_MA_PERIOD = 20
VOLUME_THRESHOLD = 1.0

# Data
KLINE_LIMIT = 200
BACKTEST_KLINE_LIMIT = 500

# Binance API
BASE_URL = "https://api.binance.com/api/v3"

# Backtest
INITIAL_CAPITAL = 10000
POSITION_SIZE_PCT = 0.02   # 2% risk per trade (back to 2% since stops are tighter now)
MIN_POSITION_VALUE_USD = 50  # Minimum position value to avoid dust trades
COMMISSION_PCT = 0.001     # 0.1% per trade

# ADX Hysteresis — reduces regime-change whipsaw
ADX_TRENDING_ENTER = 35
ADX_TRENDING_EXIT = 25

# Minimum signal strength to open a position
MIN_STRENGTH_TRENDING = 50  # Increased from 40 - filter weak signals
MIN_STRENGTH_RANGING = 30   # Increased from 20 - fewer low-quality entries

# Cooldown after a losing trade
COOLDOWN_SCANS_AFTER_LOSS = 3

# 1-minute RSI confirmation gate
RSI_1M_BLOCK_OVERBOUGHT = 70
RSI_1M_BLOCK_OVERSOLD = 30
RSI_1M_KLINE_LIMIT = 50

# Take profit and trailing stop
# Widened RR targets: short-TF fees (0.2% round-trip) were eating profits with old 1.8 ratio
TAKE_PROFIT_RR_RATIO = 2.5   # 2.5:1 R:R base (was 1.8 — too tight after fees)
TAKE_PROFIT_MIN_RR = 1.8     # Minimum TP for weak signals (was 1.2 — barely covered fees)
TAKE_PROFIT_MAX_RR = 4.0     # Maximum TP for very strong signals (was 2.5)
TRAILING_STOP_ACTIVATION_ATR = 2.5  # Activate after 2.5 ATR profit (was 2.0)
TRAILING_STOP_ATR_DISTANCE = 1.5    # Trail 1.5 ATR behind (was 1.2 — give more room)
TIGHTENED_STOP_ATR_MULTIPLIER = 1.5

# === Volatility Window Detection (short TF) ===
# Minimum ATR ratio to consider a volatility spike (current ATR / SMA(ATR, 20))
VOL_ATR_RATIO_MIN = 1.3

# Minimum volume ratio to confirm spike participation
VOL_VOLUME_RATIO_MIN = 1.2

# Minimum candle body % to confirm directional conviction
VOL_CANDLE_BODY_MIN = 0.3

# Higher TF trend detection — which TF to check for trend direction
VOL_TREND_TF = {
    "1m": "15m",   # 1m entries use 15m for trend
    "5m": "1h",    # 5m entries use 1h for trend
    "15m": "4h",   # 15m entries use 4h for trend
}

# Risk management for volatility window trades
VOL_ATR_MULTIPLIER = 2.0       # SL distance (was 1.5 — wider stop reduces noise exits)
VOL_TAKE_PROFIT_RR = 3.0       # 3:1 reward/risk (was 2.0 — ensures profit after fees)
VOL_POSITION_SIZE_PCT = 0.005  # 0.5% risk — small for leverage safety
VOL_MIN_STRENGTH = 30          # minimum signal strength to enter
VOL_COOLDOWN_CANDLES = 4       # no re-entry within 4 candles of last trade
VOL_REQUIRE_TRENDING = False   # allow short TF trades in any regime

# === Per-timeframe defaults for short TF volatility window ===
VOL_TF_DEFAULTS = {
    "1m": {
        "VOL_ATR_RATIO_MIN": 1.5,       # 1m is noisy, need stronger spike
        "VOL_VOLUME_RATIO_MIN": 1.5,     # stronger volume confirmation
        "VOL_CANDLE_BODY_MIN": 0.4,      # more decisive candles
        "VOL_ATR_MULTIPLIER": 1.5,       # was 1.0 — too tight, noise triggered stops
        "VOL_TAKE_PROFIT_RR": 2.0,       # was 1.5 — fees ate all profit on 1m
        "VOL_POSITION_SIZE_PCT": 0.003,  # smaller risk (0.3%)
        "VOL_COOLDOWN_CANDLES": 10,      # 10 candles = 10 min
    },
    "5m": {
        "VOL_COOLDOWN_CANDLES": 4,       # 4 candles = 20 min
    },
    "15m": {
        "VOL_COOLDOWN_CANDLES": 4,       # 4 candles = 60 min
    },
}

# === Higher TF trend filter (short TF entries) ===
# Only block counter-trend signals when higher TF EMA gap is strong.
# Below this threshold, both directions are allowed (trend is weak/turning).
TREND_FILTER_MIN_GAP_PCT = 1.2  # 1.2% EMA gap = strong trend required to block counter-trend (was 0.3%, too strict)

# === Exhaustion / Reversal detection (long TF) ===
# Fires SHORT when price is overextended above EMAs, or LONG when overextended below.
# Catches tops/bottoms that trend-following misses.
EXHAUSTION_RSI_OB = 70          # RSI must be this overbought for exhaustion SHORT (was 75, lowered to catch more shorts)
EXHAUSTION_RSI_OS = 25          # RSI must be this oversold for exhaustion LONG
EXHAUSTION_EMA_DISTANCE_PCT = 2.0  # price must be >2.0% from EMA21 (was 2.5%, lowered for more signals)
EXHAUSTION_STRENGTH_BASE = 40   # base strength for exhaustion signals (was 35, increased for quality)

# === Caution / Exit alerts (for manual traders) ===
# Warn when price extends beyond this % from EMA21 (lower than full exhaustion)
CAUTION_EMA_DISTANCE_PCT = 2.0  # warn at 2%, exhaustion fires at 2.5%
CAUTION_RSI_OB = 70             # RSI above this = getting overheated
CAUTION_RSI_OS = 30             # RSI below this = getting oversold

# Late entry suppression — flag entries where price already moved significantly
LATE_ENTRY_EMA_DISTANCE_PCT = 3.0  # if price >3% from EMA21 in signal direction, flag "late"

# Anti-whipsaw: minimum candles held before SIGNAL_REVERSE can trigger
MIN_HOLD_BEFORE_REVERSE = 3    # 1h = 3h hold, 4h = 12h hold

# Cooldown after a losing trade (candles to skip)
LOSS_COOLDOWN_CANDLES = 2

# Minimum confirmations for trending signals (EMA cross is required,
# then need N of 3: MACD, EMA55, Supertrend)
# Reduced from 2 to 1 to allow more SHORT signals in trending markets
MIN_CONFIRMS_TRENDING = 2  # Require 2/3 confirmations (was 1, too lenient → weak signals)

# === Per-coin optimized parameters (from grid search on 90d Binance data) ===
# Override ATR_MULTIPLIER, TAKE_PROFIT_RR_RATIO, ADX_THRESHOLD, MIN_CONFIRMS
# per coin. Missing keys fall back to global defaults above.
COIN_PARAMS = {
    "BTC": {
        "ATR_MULTIPLIER": 2.5,  # Wider stop (was 1.8) — 15m noise was stopping out valid trades
        "ADX_THRESHOLD": 30,
        "TAKE_PROFIT_RR_RATIO": 3.0,  # Higher TP (was 2.0) — 0.2% fee eats 1.8 RR at 15m
    },
    "ETH": {
        "ATR_MULTIPLIER": 2.5,  # Wider stop (was 1.8) — ETH volatile, needs room
        "ADX_THRESHOLD": 25,
        "TAKE_PROFIT_RR_RATIO": 3.0,  # Higher TP (was 2.0)
    },
    "SOL": {
        "ATR_MULTIPLIER": 2.0,  # Slight increase (was 1.5) — SOL profitable, careful adjustment
        "ADX_THRESHOLD": 25,
        "TAKE_PROFIT_RR_RATIO": 2.5,  # Moderate increase (was 2.0)
    },
    "ZEC": {
        "ATR_MULTIPLIER": 2.5,  # Wider stop (was 2.0)
        "ADX_THRESHOLD": 20,
        # Short TF vol window overrides (optimized: 5m +2.1%, 15m +2.2%)
        "VOL_ATR_RATIO_MIN": 1.3,
        "VOL_ATR_MULTIPLIER": 2.0,
        "VOL_TAKE_PROFIT_RR": 2.0,
        "TAKE_PROFIT_RR_RATIO": 3.0,  # Higher TP (was not set, fell back to old 1.8 global)
        # Per-TF overrides for ZEC
        "TF_OVERRIDES": {
            "1m": {
                "VOL_ATR_RATIO_MIN": 1.8,
                "VOL_ATR_MULTIPLIER": 1.5,  # 1m: still tighter than longer TFs
                "VOL_TAKE_PROFIT_RR": 2.0,  # was 1.5 — fees ate all profit on 1m
                "VOL_POSITION_SIZE_PCT": 0.003,
                "VOL_COOLDOWN_CANDLES": 8,
            },
        },
        # Squeeze-aware trading (supply squeeze + negative funding + high OI)
        "SQUEEZE_ENABLED": True,
        "SQUEEZE_FUNDING_THRESHOLD": -0.0003,   # funding below this = squeeze active
        "SQUEEZE_OI_USD_MIN": 200_000_000,       # OI above $200M = significant leverage
        "SQUEEZE_LONG_BOOST": 20,                # extra strength for LONG signals
        "SQUEEZE_SHORT_PENALTY": -30,            # strength penalty for SHORT signals
        "SQUEEZE_TP_MULTIPLIER": 1.5,            # multiply TP ratio by 1.5x during squeeze
        "SQUEEZE_TRAILING_ACTIVATION_MULT": 0.75, # activate trailing earlier
        "SQUEEZE_EXHAUSTION_DISTANCE_MULT": 2.0,  # 2x wider exhaustion threshold
    },
}


# === Market Context — external indicator thresholds ===
# Fear & Greed boundaries (0-100 scale)
MARKET_FG_EXTREME_FEAR = 20
MARKET_FG_FEAR = 40
MARKET_FG_GREED = 60
MARKET_FG_EXTREME_GREED = 80
MARKET_FG_EXTREME_BONUS = 10    # strength adjustment for extreme F&G
MARKET_FG_MILD_BONUS = 5        # strength adjustment for mild F&G

# Funding Rate thresholds (decimal, e.g. 0.0003 = 0.03%)
MARKET_FUNDING_MILD_THRESHOLD = 0.0003
MARKET_FUNDING_EXTREME_THRESHOLD = 0.001
MARKET_FUNDING_MILD_BONUS = 5
MARKET_FUNDING_EXTREME_BONUS = 10

# Long/Short Ratio thresholds
MARKET_LS_CROWD_LONG = 2.0      # ratio > 2.0 = crowd very long
MARKET_LS_CROWD_SHORT = 0.5     # ratio < 0.5 = crowd very short
MARKET_LS_BONUS = 5

# Max net adjustment from market context (prevents overwhelming technicals)
MARKET_MAX_ADJUSTMENT = 15
MARKET_MAX_ADJUSTMENT_SQUEEZE = 35  # higher cap when squeeze is active

# === Squeeze detection defaults (per-coin override via COIN_PARAMS) ===
SQUEEZE_ENABLED = False
SQUEEZE_FUNDING_THRESHOLD = -0.0003
SQUEEZE_OI_USD_MIN = 200_000_000
SQUEEZE_LONG_BOOST = 20
SQUEEZE_SHORT_PENALTY = -30
SQUEEZE_TP_MULTIPLIER = 1.5
SQUEEZE_TRAILING_ACTIVATION_MULT = 0.75
SQUEEZE_EXHAUSTION_DISTANCE_MULT = 2.0

# How often to refresh market context (seconds)
MARKET_REFRESH_INTERVAL = 300   # 5 minutes


# === Active trading pairs for unified bot ===
# Each entry: (coin, timeframe) -> config dict
# scan_interval_min: how often to scan this pair (minutes)
# capital: starting capital for paper trading this pair
TRADING_COINS = ["BTC", "ETH", "SOL", "ZEC"]
TRADING_TIMEFRAMES = ["15m", "1h", "4h"]
TF_SCAN_INTERVALS = {"15m": 5, "1h": 15, "4h": 60}

TRADING_PAIRS = {
    (coin, tf): {"scan_interval_min": TF_SCAN_INTERVALS[tf], "capital": 2000}
    for coin in TRADING_COINS for tf in TRADING_TIMEFRAMES
}
# Total capital: 4 coins × 3 TFs × $2000 = $24,000


def get_coin_param(coin, param, timeframe=None):
    """Get a parameter with resolution: TF_OVERRIDES[tf] > COIN_PARAMS[coin] > VOL_TF_DEFAULTS[tf] > globals()."""
    coin_cfg = COIN_PARAMS.get(coin.upper(), {}) if coin else {}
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
