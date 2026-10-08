from hl_data.config import (
    TIMEFRAMES, BB_PERIOD, BB_STD_DEV,
    RSI_PERIOD, RSI_OVERBOUGHT, RSI_OVERSOLD,
    KLINE_LIMIT, BASE_URL,
)


def test_timeframes():
    expected = ["1m", "5m", "15m", "30m", "1h", "4h", "1d"]
    assert TIMEFRAMES == expected


def test_bollinger_bands_params():
    assert BB_PERIOD == 20
    assert BB_STD_DEV == 2


def test_rsi_params():
    assert RSI_PERIOD == 14
    assert RSI_OVERBOUGHT == 65
    assert RSI_OVERSOLD == 35


def test_data_limits():
    assert KLINE_LIMIT == 500


def test_base_url():
    assert BASE_URL == "https://api.hyperliquid.xyz/info"
