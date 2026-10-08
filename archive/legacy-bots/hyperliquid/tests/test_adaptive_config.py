from adaptive_strategy.config import (
    TIMEFRAMES,
    ADX_PERIOD, ADX_THRESHOLD,
    EMA_FAST, EMA_SLOW, EMA_TREND,
    MACD_FAST, MACD_SLOW, MACD_SIGNAL,
    SUPERTREND_PERIOD, SUPERTREND_MULTIPLIER,
    BB_PERIOD, BB_STD_DEV,
    RSI_PERIOD, RSI_OVERBOUGHT, RSI_OVERSOLD,
    ATR_PERIOD, ATR_MULTIPLIER,
    VOLUME_MA_PERIOD, VOLUME_THRESHOLD,
    KLINE_LIMIT, BACKTEST_KLINE_LIMIT,
    BASE_URL,
    INITIAL_CAPITAL, POSITION_SIZE_PCT, COMMISSION_PCT,
)


def test_timeframes():
    expected = ["1m", "5m", "15m", "30m", "1h", "4h", "1d"]
    assert TIMEFRAMES == expected


def test_adx_params():
    assert ADX_PERIOD == 14
    assert ADX_THRESHOLD == 25


def test_ema_params():
    assert EMA_FAST == 8
    assert EMA_SLOW == 21
    assert EMA_TREND == 55


def test_macd_params():
    assert MACD_FAST == 12
    assert MACD_SLOW == 26
    assert MACD_SIGNAL == 9


def test_supertrend_params():
    assert SUPERTREND_PERIOD == 10
    assert SUPERTREND_MULTIPLIER == 4.0


def test_bb_params():
    assert BB_PERIOD == 20
    assert BB_STD_DEV == 2.0


def test_rsi_params():
    assert RSI_PERIOD == 14
    assert RSI_OVERBOUGHT == 65
    assert RSI_OVERSOLD == 35


def test_atr_params():
    assert ATR_PERIOD == 21
    assert ATR_MULTIPLIER == 2.5


def test_volume_params():
    assert VOLUME_MA_PERIOD == 20
    assert VOLUME_THRESHOLD == 1.0


def test_data_limits():
    assert KLINE_LIMIT == 200
    assert BACKTEST_KLINE_LIMIT == 500


def test_base_url():
    assert BASE_URL == "https://api.hyperliquid.xyz/info"


def test_backtest_params():
    assert INITIAL_CAPITAL == 10000
    assert POSITION_SIZE_PCT == 0.02
    assert COMMISSION_PCT == 0.001
