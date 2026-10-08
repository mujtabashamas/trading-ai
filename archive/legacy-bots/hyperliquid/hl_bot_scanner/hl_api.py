import requests
import time

HL_INFO_URL = "https://api.hyperliquid.xyz/info"


def get_recent_trades(coin: str) -> list:
    """Get recent trades for a coin (no wallet addresses)."""
    resp = requests.post(HL_INFO_URL, json={"type": "recentTrades", "coin": coin})
    resp.raise_for_status()
    return resp.json()


def get_user_fills(user: str, start_time: int, end_time: int | None = None) -> list:
    """Get fills for a specific user within a time range. Max 2000 per call."""
    payload = {
        "type": "userFillsByTime",
        "user": user,
        "startTime": start_time,
    }
    if end_time:
        payload["endTime"] = end_time
    resp = requests.post(HL_INFO_URL, json=payload)
    resp.raise_for_status()
    return resp.json()


def get_user_state(user: str) -> dict:
    """Get a user's current clearinghouse state (positions, margin, etc.)."""
    resp = requests.post(HL_INFO_URL, json={"type": "clearinghouseState", "user": user})
    resp.raise_for_status()
    return resp.json()


def get_meta() -> dict:
    """Get exchange metadata (coin list, decimals, etc.)."""
    resp = requests.post(HL_INFO_URL, json={"type": "meta"})
    resp.raise_for_status()
    return resp.json()
