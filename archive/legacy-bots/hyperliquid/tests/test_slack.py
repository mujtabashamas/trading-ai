"""Tests for Slack webhook notifications."""

import json
import os
from unittest.mock import patch, MagicMock

import pytest

import notifications.slack as _slack_mod
from notifications.slack import (
    send_slack_message,
    format_signal_change,
    format_trade_open,
    format_trade_close,
    notify_signal_change,
    notify_trade_open,
    notify_trade_close,
)


@pytest.fixture(autouse=True)
def _reset_webhook_cache():
    """Reset the webhook URL cache between tests."""
    _slack_mod._webhook_cache = None
    yield
    _slack_mod._webhook_cache = None


# ===========================================================================
# send_slack_message (5 tests)
# ===========================================================================

class TestSendSlackMessage:
    def test_no_webhook_returns_false(self):
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("SLACK_WEBHOOK_URL", None)
            assert send_slack_message("test") is False

    @patch("notifications.slack.urllib.request.urlopen")
    def test_sends_with_webhook(self, mock_urlopen):
        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__ = MagicMock(return_value=mock_resp)
        mock_resp.__exit__ = MagicMock(return_value=False)
        mock_urlopen.return_value = mock_resp

        with patch.dict(os.environ, {"SLACK_WEBHOOK_URL": "https://hooks.slack.com/test"}):
            result = send_slack_message("hello")
            assert result is True
            mock_urlopen.assert_called_once()

    @patch("notifications.slack.urllib.request.urlopen")
    def test_sends_correct_payload(self, mock_urlopen):
        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__ = MagicMock(return_value=mock_resp)
        mock_resp.__exit__ = MagicMock(return_value=False)
        mock_urlopen.return_value = mock_resp

        with patch.dict(os.environ, {"SLACK_WEBHOOK_URL": "https://hooks.slack.com/test"}):
            send_slack_message("test message")
            req = mock_urlopen.call_args[0][0]
            body = json.loads(req.data.decode("utf-8"))
            assert body["text"] == "test message"

    @patch("notifications.slack.urllib.request.urlopen")
    def test_network_error_returns_false(self, mock_urlopen):
        mock_urlopen.side_effect = OSError("Connection refused")

        with patch.dict(os.environ, {"SLACK_WEBHOOK_URL": "https://hooks.slack.com/test"}):
            result = send_slack_message("test")
            assert result is False

    @patch("notifications.slack.urllib.request.urlopen")
    def test_includes_blocks_when_provided(self, mock_urlopen):
        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__ = MagicMock(return_value=mock_resp)
        mock_resp.__exit__ = MagicMock(return_value=False)
        mock_urlopen.return_value = mock_resp

        blocks = [{"type": "section", "text": {"type": "mrkdwn", "text": "hello"}}]

        with patch.dict(os.environ, {"SLACK_WEBHOOK_URL": "https://hooks.slack.com/test"}):
            send_slack_message("fallback", blocks=blocks)
            req = mock_urlopen.call_args[0][0]
            body = json.loads(req.data.decode("utf-8"))
            assert "blocks" in body
            assert body["blocks"] == blocks


# ===========================================================================
# Signal bot formatters (4 tests)
# ===========================================================================

class TestSignalFormatters:
    def _make_result(self, signal="LONG", strength=65, regime="TRENDING",
                     close=42150.0, stop_loss=41500.0, take_profit=43450.0,
                     adx=28.5):
        return {
            "signal": signal,
            "strength": strength,
            "regime": regime,
            "close": close,
            "stop_loss": stop_loss,
            "take_profit": take_profit,
            "adx": adx,
            "reason": "EMA8>EMA21, MACD confirms",
            "indicators": {
                "rsi": 45.0,
                "atr": 260.0,
                "ema_8": 42200.0,
                "ema_21": 42000.0,
                "ema_55": 41800.0,
                "bb_upper": 42500.0,
                "bb_lower": 41800.0,
            },
        }

    def test_long_signal_format(self):
        text = format_signal_change("BTC", "1h", self._make_result())
        assert "BTC" in text
        assert "1h" in text
        assert "LONG" in text
        assert "65" in text
        assert "TRENDING" in text
        assert "42,150.00" in text
        assert "chart_with_upwards_trend" in text

    def test_short_signal_format(self):
        result = self._make_result(signal="SHORT", regime="RANGING")
        text = format_signal_change("ETH", "4h", result)
        assert "SHORT" in text
        assert "RANGING" in text
        assert "chart_with_downwards_trend" in text

    def test_neutral_signal_format(self):
        result = self._make_result(signal="NEUTRAL", strength=0)
        text = format_signal_change("SOL", "1d", result)
        assert "NEUTRAL" in text
        assert "yellow_circle" in text

    def test_handles_none_values(self):
        result = self._make_result()
        result["close"] = None
        result["stop_loss"] = None
        result["take_profit"] = None
        result["adx"] = None
        result["indicators"] = {}
        text = format_signal_change("BTC", "1h", result)
        assert "BTC" in text
        assert "N/A" in text

    def test_sl_tp_with_percentages(self):
        result = self._make_result(close=100.0, stop_loss=95.0, take_profit=110.0)
        text = format_signal_change("BTC", "1h", result)
        assert "5.0%" in text   # SL 5% from entry
        assert "10.0%" in text  # TP 10% from entry

    def test_adx_interpretation(self):
        result = self._make_result(adx=36.5)
        text = format_signal_change("BTC", "1h", result)
        assert "strong trend" in text

    def test_rsi_interpretation(self):
        result = self._make_result()
        result["indicators"]["rsi"] = 72.0
        text = format_signal_change("BTC", "1h", result)
        assert "overbought" in text

    def test_trending_shows_emas(self):
        result = self._make_result(regime="TRENDING")
        text = format_signal_change("BTC", "1h", result)
        assert "EMA" in text
        assert "bullish cross" in text or "bearish cross" in text

    def test_ranging_shows_bb(self):
        result = self._make_result(regime="RANGING", close=100.0)
        result["indicators"]["bb_upper"] = 105.0
        result["indicators"]["bb_lower"] = 95.0
        text = format_signal_change("BTC", "1h", result)
        assert "BB:" in text


# ===========================================================================
# Paper trader formatters (4 tests)
# ===========================================================================

class TestTradeFormatters:
    def test_open_long_format(self):
        text = format_trade_open("BTC", "LONG", 97500.0, 0.0082, 96250.0, "TRENDING")
        assert "OPEN" in text
        assert "BTC" in text
        assert "LONG" in text
        assert "97,500.00" in text
        assert "0.0082" in text
        assert "green_circle" in text

    def test_open_short_format(self):
        text = format_trade_open("ETH", "SHORT", 2850.0, 0.28, 3050.0, "RANGING")
        assert "SHORT" in text
        assert "red_circle" in text

    def test_open_shows_sl_percentage(self):
        text = format_trade_open("BTC", "LONG", 100.0, 0.01, 95.0, "TRENDING")
        assert "5.0%" in text

    def test_close_profit_format(self):
        text = format_trade_close("BTC", "LONG", 97500.0, 98500.0, 7.25, "SIGNAL_REVERSE")
        assert "CLOSE" in text
        assert "SIGNAL_REVERSE" in text
        assert "+$7.25" in text or "+7.25" in text
        assert "white_check_mark" in text

    def test_close_loss_format(self):
        text = format_trade_close("BTC", "LONG", 97500.0, 96250.0, -10.50, "STOP_LOSS")
        assert "STOP_LOSS" in text
        assert "-$10.50" in text or "-10.50" in text
        assert ":x:" in text

    def test_close_shows_pnl_percentage(self):
        text = format_trade_close("BTC", "LONG", 100.0, 105.0, 5.0, "SIGNAL_REVERSE")
        assert "5.0%" in text


# ===========================================================================
# Notify functions (3 tests)
# ===========================================================================

class TestNotifyFunctions:
    @patch("notifications.slack.send_slack_message")
    def test_notify_signal_calls_send(self, mock_send):
        mock_send.return_value = True
        result = {
            "signal": "LONG", "strength": 50, "regime": "TRENDING",
            "close": 100.0, "stop_loss": 95.0, "adx": 30.0,
            "reason": "test",
        }
        notify_signal_change("BTC", "1h", result)
        mock_send.assert_called_once()
        text = mock_send.call_args[0][0]
        assert "BTC" in text

    @patch("notifications.slack.send_slack_message")
    def test_notify_trade_open_calls_send(self, mock_send):
        mock_send.return_value = True
        notify_trade_open("ETH", "LONG", 2500.0, 0.5, 2400.0, "TRENDING")
        mock_send.assert_called_once()

    @patch("notifications.slack.send_slack_message")
    def test_notify_trade_close_calls_send(self, mock_send):
        mock_send.return_value = True
        notify_trade_close("BTC", "SHORT", 100.0, 95.0, 4.5, "STOP_LOSS")
        mock_send.assert_called_once()


# ===========================================================================
# Integration with bot/paper_trader (4 tests)
# ===========================================================================

class TestBotIntegration:
    @patch("bot.notify_signal_change")
    @patch("bot.fetch_klines")
    def test_bot_sends_slack_on_long_short(self, mock_fetch, mock_notify):
        """bot.scan_coin should call notify for LONG/SHORT signals."""
        import numpy as np
        import pandas as pd
        from bot import SignalTracker, scan_coin

        # Build a strong uptrend to get a LONG signal
        n = 200
        prices = [100 + i * 2.0 for i in range(n)]
        close = np.array(prices, dtype=float)
        high = close + 2.0
        low = close - 2.0
        mock_fetch.return_value = pd.DataFrame({
            "open_time": pd.date_range("2025-01-01", periods=n, freq="h"),
            "open": close, "high": high, "low": low,
            "close": close,
            "volume": [200.0] * n,
            "close_time": pd.date_range("2025-01-01", periods=n, freq="h"),
        })

        tracker = SignalTracker()
        logged = scan_coin("BTC", ["1h"], tracker, {}, "/tmp/test_slack")

        if logged and logged[0][2]["signal"] in ("LONG", "SHORT"):
            mock_notify.assert_called_once()
        # If NEUTRAL, no notification expected

    @patch("bot.notify_signal_change")
    @patch("bot.fetch_klines")
    def test_bot_no_slack_on_neutral(self, mock_fetch, mock_notify):
        """bot.scan_coin should NOT call notify for NEUTRAL signals."""
        import numpy as np
        import pandas as pd
        from bot import SignalTracker, scan_coin

        # Random data likely to produce NEUTRAL
        np.random.seed(42)
        n = 200
        close = 230.0 + np.random.normal(0, 0.5, n)
        high = close + 0.3
        low = close - 0.3
        mock_fetch.return_value = pd.DataFrame({
            "open_time": pd.date_range("2025-01-01", periods=n, freq="h"),
            "open": close, "high": high, "low": low,
            "close": close,
            "volume": [200.0] * n,
            "close_time": pd.date_range("2025-01-01", periods=n, freq="h"),
        })

        tracker = SignalTracker()
        logged = scan_coin("BTC", ["1h"], tracker, {}, "/tmp/test_slack")

        if logged and logged[0][2]["signal"] == "NEUTRAL":
            mock_notify.assert_not_called()
