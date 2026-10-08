import pandas as pd
from unittest.mock import patch, MagicMock
from hl_data.data_fetcher import fetch_klines, _interval_to_ms


def _mock_hl_kline_response():
    """Return minimal valid Hyperliquid candle response data."""
    return [
        {
            "t": 1700000000000,   # open_time
            "T": 1700003599999,   # close_time
            "o": "240.00",        # open
            "h": "245.00",        # high
            "l": "238.00",        # low
            "c": "242.00",        # close
            "v": "100.5",         # volume
            "n": 150,             # number of trades
            "i": "1h",            # interval
            "s": "ZEC",           # symbol
        }
    ]


@patch("hl_data.data_fetcher.requests.post")
def test_fetch_klines_returns_dataframe(mock_post):
    mock_resp = MagicMock()
    mock_resp.json.return_value = _mock_hl_kline_response()
    mock_resp.raise_for_status = MagicMock()
    mock_post.return_value = mock_resp

    df = fetch_klines("ZEC", "1h", limit=1)
    assert isinstance(df, pd.DataFrame)
    assert len(df) == 1
    assert df.iloc[0]["close"] == 242.00
    assert df.iloc[0]["volume"] == 100.5


@patch("hl_data.data_fetcher.requests.post")
def test_fetch_klines_columns(mock_post):
    mock_resp = MagicMock()
    mock_resp.json.return_value = _mock_hl_kline_response()
    mock_resp.raise_for_status = MagicMock()
    mock_post.return_value = mock_resp

    df = fetch_klines("ZEC", "1h", limit=1)
    for col in ["open", "high", "low", "close", "volume", "open_time", "close_time"]:
        assert col in df.columns


@patch("hl_data.data_fetcher.requests.post")
def test_fetch_klines_numeric_types(mock_post):
    mock_resp = MagicMock()
    mock_resp.json.return_value = _mock_hl_kline_response()
    mock_resp.raise_for_status = MagicMock()
    mock_post.return_value = mock_resp

    df = fetch_klines("ZEC", "1h", limit=1)
    for col in ["open", "high", "low", "close", "volume"]:
        assert df[col].dtype == float


@patch("hl_data.data_fetcher.requests.post")
def test_fetch_klines_uses_post(mock_post):
    """Verify we use POST, not GET."""
    mock_resp = MagicMock()
    mock_resp.json.return_value = _mock_hl_kline_response()
    mock_resp.raise_for_status = MagicMock()
    mock_post.return_value = mock_resp

    fetch_klines("ZEC", "1h", limit=1)
    mock_post.assert_called_once()
    call_kwargs = mock_post.call_args
    assert call_kwargs.kwargs.get("json") is not None
    payload = call_kwargs.kwargs["json"]
    assert payload["type"] == "candleSnapshot"
    assert payload["req"]["coin"] == "ZEC"
    assert payload["req"]["interval"] == "1h"


@patch("hl_data.data_fetcher.requests.post")
def test_fetch_klines_empty_response(mock_post):
    mock_resp = MagicMock()
    mock_resp.json.return_value = []
    mock_resp.raise_for_status = MagicMock()
    mock_post.return_value = mock_resp

    df = fetch_klines("ZEC", "1h", limit=1)
    assert isinstance(df, pd.DataFrame)
    assert len(df) == 0


@patch("hl_data.data_fetcher.requests.post")
def test_fetch_klines_drops_extra_columns(mock_post):
    """HL response has extra fields (n, i, s) that should be dropped."""
    mock_resp = MagicMock()
    mock_resp.json.return_value = _mock_hl_kline_response()
    mock_resp.raise_for_status = MagicMock()
    mock_post.return_value = mock_resp

    df = fetch_klines("ZEC", "1h", limit=1)
    assert "n" not in df.columns
    assert "i" not in df.columns
    assert "s" not in df.columns


def test_interval_to_ms():
    assert _interval_to_ms("1m") == 60_000
    assert _interval_to_ms("5m") == 300_000
    assert _interval_to_ms("1h") == 3_600_000
    assert _interval_to_ms("4h") == 14_400_000
    assert _interval_to_ms("1d") == 86_400_000
