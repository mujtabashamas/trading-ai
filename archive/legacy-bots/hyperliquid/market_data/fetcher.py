"""Hyperliquid market data fetchers — funding rate, OI, and sentiment.

All fetchers are cached and fail silently (bot continues without market data).
"""

import time
import requests

_cache = {}

FEAR_GREED_URL = "https://api.alternative.me/fng/"
HL_INFO_URL = "https://api.hyperliquid.xyz/info"


def _cached(key, ttl_seconds, fetch_fn):
    entry = _cache.get(key)
    if entry and time.time() - entry["ts"] < ttl_seconds:
        return entry["data"]
    try:
        data = fetch_fn()
        if data is not None:
            _cache[key] = {"data": data, "ts": time.time()}
        return data
    except Exception as e:
        print(f"[hl_market] {key} fetch error: {e}")
        if entry:
            return entry["data"]
        return None


def _hl_coin(coin: str) -> str:
    """Convert flx:GOLD -> GOLD, flx:SILVER -> SILVER for HL API."""
    return coin.replace("flx:", "").upper()


def _fetch_fear_greed_raw():
    resp = requests.get(FEAR_GREED_URL, params={"limit": 7}, timeout=10)
    resp.raise_for_status()
    items = resp.json()["data"]
    if not items:
        return None
    values = [int(x["value"]) for x in items]
    return {
        "value": values[0],
        "label": items[0]["value_classification"],
        "avg_7d": round(sum(values) / len(values)),
        "trend": "rising" if values[0] > values[-1] else ("falling" if values[0] < values[-1] else "flat"),
    }


def fetch_fear_greed():
    return _cached("fear_greed", 3600, _fetch_fear_greed_raw)


def _fetch_hl_meta_raw():
    """Fetch all HL perp metadata + asset contexts in one call."""
    resp = requests.post(HL_INFO_URL, json={"type": "metaAndAssetCtxs"}, timeout=10)
    resp.raise_for_status()
    meta, ctxs = resp.json()
    coins = [u["name"] for u in meta["universe"]]
    result = {}
    for i, coin in enumerate(coins):
        if i < len(ctxs):
            result[coin] = ctxs[i]
    return result


def _get_hl_asset_ctx(coin: str):
    """Get HL asset context for a coin. Cached 60s."""
    raw_coin = _hl_coin(coin)
    data = _cached("hl_meta", 60, _fetch_hl_meta_raw)
    if data is None:
        return None
    return data.get(raw_coin)


def fetch_funding_rate(coin: str):
    """Fetch HL funding rate. Returns {"rate": 0.0001, "oi": ..., "mark_px": ...} or None."""
    ctx = _get_hl_asset_ctx(coin)
    if not ctx:
        return None
    try:
        return {
            "rate": float(ctx.get("funding", 0)),
            "mark_px": float(ctx.get("markPx", 0)),
            "oi": float(ctx.get("openInterest", 0)),
        }
    except (ValueError, TypeError):
        return None


def fetch_open_interest(coin: str):
    """Fetch HL open interest. Returns {"oi": ..., "oi_value_usd": ...} or None."""
    ctx = _get_hl_asset_ctx(coin)
    if not ctx:
        return None
    try:
        oi = float(ctx.get("openInterest", 0))
        mark = float(ctx.get("markPx", 0))
        return {
            "oi": oi,
            "oi_value_usd": oi * mark if mark > 0 else None,
        }
    except (ValueError, TypeError):
        return None
