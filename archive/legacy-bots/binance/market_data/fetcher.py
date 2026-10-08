"""Cached fetchers for external market indicators.

All fetchers return a dict on success or None on failure.
Bot continues without market data if APIs are down.
"""

import time
import requests

# ---------------------------------------------------------------------------
# Simple time-based cache
# ---------------------------------------------------------------------------

_cache = {}


def _cached(key, ttl_seconds, fetch_fn):
    """Return cached value if fresh, otherwise call fetch_fn and cache."""
    entry = _cache.get(key)
    if entry and time.time() - entry["ts"] < ttl_seconds:
        return entry["data"]
    try:
        data = fetch_fn()
        if data is not None:
            _cache[key] = {"data": data, "ts": time.time()}
        return data
    except Exception as e:
        print(f"[market_data] {key} fetch error: {e}")
        # Return stale cache if available
        if entry:
            return entry["data"]
        return None


# ---------------------------------------------------------------------------
# Fear & Greed Index (alternative.me — free, no auth)
# ---------------------------------------------------------------------------

FEAR_GREED_URL = "https://api.alternative.me/fng/"
FEAR_GREED_TTL = 3600  # 60 min cache (updates daily)


def _fetch_fear_greed_raw():
    resp = requests.get(FEAR_GREED_URL, params={"limit": 7}, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    items = data["data"]
    if not items:
        return None
    # Current value
    current = items[0]
    # 7-day rolling average
    values = [int(x["value"]) for x in items]
    avg_7d = round(sum(values) / len(values))
    return {
        "value": int(current["value"]),
        "label": current["value_classification"],
        "timestamp": int(current["timestamp"]),
        "avg_7d": avg_7d,
        "trend": "rising" if values[0] > values[-1] else ("falling" if values[0] < values[-1] else "flat"),
    }


def fetch_fear_greed():
    """Fetch Fear & Greed Index. Returns {"value": 40, "label": "Fear", ...} or None."""
    return _cached("fear_greed", FEAR_GREED_TTL, _fetch_fear_greed_raw)


# ---------------------------------------------------------------------------
# Funding Rate (Binance Futures — free, no auth)
# ---------------------------------------------------------------------------

FUNDING_RATE_URL = "https://fapi.binance.com/fapi/v1/fundingRate"
FUNDING_RATE_TTL = 300  # 5 min cache

# Map spot symbols to futures symbols
_FUTURES_SYMBOL = {
    "BTC": "BTCUSDT",
    "ETH": "ETHUSDT",
    "SOL": "SOLUSDT",
    "ZEC": "ZECUSDT",
    "XAU": "XAUUSDT",   # Gold
    "XAG": "XAGUSDT",   # Silver
}


def _futures_sym(coin):
    return _FUTURES_SYMBOL.get(coin.upper(), f"{coin.upper()}USDT")


def _fetch_funding_rate_raw(symbol):
    resp = requests.get(
        FUNDING_RATE_URL,
        params={"symbol": symbol, "limit": 1},
        timeout=10,
    )
    resp.raise_for_status()
    data = resp.json()
    if not data:
        return None
    item = data[-1]
    return {
        "rate": float(item["fundingRate"]),
        "mark_price": float(item.get("markPrice", 0)),
        "time": item["fundingTime"],
    }


def fetch_funding_rate(coin):
    """Fetch latest funding rate for a coin. Returns {"rate": 0.0001, ...} or None."""
    sym = _futures_sym(coin)
    return _cached(f"funding_{sym}", FUNDING_RATE_TTL,
                   lambda: _fetch_funding_rate_raw(sym))


# ---------------------------------------------------------------------------
# Long/Short Ratio (Binance Futures — free, no auth)
# ---------------------------------------------------------------------------

LS_RATIO_URL = "https://fapi.binance.com/futures/data/globalLongShortAccountRatio"
LS_RATIO_TTL = 300  # 5 min cache


def _fetch_ls_ratio_raw(symbol):
    resp = requests.get(
        LS_RATIO_URL,
        params={"symbol": symbol, "period": "1h", "limit": 1},
        timeout=10,
    )
    resp.raise_for_status()
    data = resp.json()
    if not data:
        return None
    item = data[-1]
    return {
        "ratio": float(item["longShortRatio"]),
        "long_pct": float(item["longAccount"]) * 100,
        "short_pct": float(item["shortAccount"]) * 100,
        "timestamp": int(item["timestamp"]),
    }


def fetch_long_short_ratio(coin):
    """Fetch L/S ratio for a coin. Returns {"ratio": 1.23, "long_pct": 55.1, ...} or None."""
    sym = _futures_sym(coin)
    return _cached(f"ls_ratio_{sym}", LS_RATIO_TTL,
                   lambda: _fetch_ls_ratio_raw(sym))


# ---------------------------------------------------------------------------
# Open Interest (Binance Futures — free, no auth)
# ---------------------------------------------------------------------------

OI_URL = "https://fapi.binance.com/fapi/v1/openInterest"
OI_TTL = 60  # 1 min cache

# Approximate prices for USD conversion (updated by fetch_open_interest)
_MARK_PRICES = {}


def _fetch_oi_raw(symbol):
    resp = requests.get(
        OI_URL,
        params={"symbol": symbol},
        timeout=10,
    )
    resp.raise_for_status()
    data = resp.json()
    oi = float(data["openInterest"])

    # Try to get mark price for USD conversion
    mark = _MARK_PRICES.get(symbol, 0)
    oi_usd = oi * mark if mark > 0 else None

    return {
        "oi": oi,
        "oi_value_usd": oi_usd,
        "timestamp": data["time"],
    }


def fetch_open_interest(coin):
    """Fetch open interest for a coin. Returns {"oi": 12345.6, "oi_value_usd": ..., ...} or None."""
    sym = _futures_sym(coin)

    # Update mark price from funding rate data if available
    fr = fetch_funding_rate(coin)
    if fr and fr.get("mark_price"):
        _MARK_PRICES[sym] = fr["mark_price"]

    return _cached(f"oi_{sym}", OI_TTL, lambda: _fetch_oi_raw(sym))


# ---------------------------------------------------------------------------
# OI History Trend (Binance Futures — free, no auth)
# ---------------------------------------------------------------------------

OI_HIST_URL = "https://fapi.binance.com/futures/data/openInterestHist"
OI_HIST_TTL = 300  # 5 min cache


def _fetch_oi_trend_raw(symbol):
    resp = requests.get(
        OI_HIST_URL,
        params={"symbol": symbol, "period": "1h", "limit": 8},
        timeout=10,
    )
    resp.raise_for_status()
    data = resp.json()
    if not data or len(data) < 2:
        return None
    values = [float(x["sumOpenInterestValue"]) for x in data]
    latest = values[-1]
    oldest = values[0]
    change_pct = (latest - oldest) / oldest * 100 if oldest > 0 else 0
    return {
        "oi_value_usd": latest,
        "oi_change_8h_pct": round(change_pct, 2),
        "trend": "rising" if change_pct > 2 else ("falling" if change_pct < -2 else "flat"),
    }


def fetch_oi_trend(coin):
    """Fetch OI trend (8h change) for a coin. Returns {"oi_value_usd": ..., "oi_change_8h_pct": ..., "trend": ...} or None."""
    sym = _futures_sym(coin)
    return _cached(f"oi_trend_{sym}", OI_HIST_TTL, lambda: _fetch_oi_trend_raw(sym))
