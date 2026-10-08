"""Slack webhook notifications — silent no-op if webhook not configured."""

import json
import urllib.request
import urllib.error
from config import SLACK_WEBHOOK_URL, SLACK_ENABLED, logger


def send(text: str) -> bool:
    """Send a plain-text message to Slack. Returns True on success."""
    if not SLACK_ENABLED or not SLACK_WEBHOOK_URL:
        return False
    try:
        data = json.dumps({"text": text}).encode("utf-8")
        req = urllib.request.Request(
            SLACK_WEBHOOK_URL, data=data,
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status == 200
    except (urllib.error.URLError, OSError, ValueError) as e:
        logger.error(f"Slack send failed: {e}")
        return False


def _fmt(val):
    """Format a number for display."""
    if isinstance(val, float):
        if val >= 1:
            return f"{val:,.2f}"
        return f"{val:.10f}".rstrip("0").rstrip(".")
    return str(val)


def notify_buy(token: dict, price: float, reason: str):
    """Send buy signal notification."""
    text = (
        f":chart_with_upwards_trend: *BUY — {token['token_name']}*\n"
        f"Reason: {reason}\n"
        f"Network: {token['network']}\n"
        f"Price: ${_fmt(price)}\n"
        f"Market Cap: ${_fmt(token['market_cap'])}\n"
        f"Liquidity: ${_fmt(token['liquidity'])}\n"
        f"24h Volume: ${_fmt(token['volume_24h'])}\n"
        f"Age: {token['age_hours']}h\n"
        f"Pool: `{token['pool_address']}`"
    )
    send(text)


def notify_sell(token_name: str, network: str, entry_price: float,
                exit_price: float, pnl_pct: float):
    """Send sell signal notification."""
    emoji = ":white_check_mark:" if pnl_pct >= 0 else ":x:"
    text = (
        f"{emoji} *SELL — {token_name}*\n"
        f"Network: {network}\n"
        f"Entry: ${_fmt(entry_price)} → Exit: ${_fmt(exit_price)}\n"
        f"PnL: *{pnl_pct:+.2f}%*"
    )
    send(text)
