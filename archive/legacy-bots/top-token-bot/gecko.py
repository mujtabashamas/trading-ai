"""GeckoTerminal API client — discover trending pools and fetch OHLCV data."""

import time
import datetime
import requests
import pandas as pd
from urllib.parse import urlencode
from config import logger, GECKO_API_KEY, MAX_CALLS_PER_MINUTE, MAX_PAGES, MAX_CANDLES, NETWORKS


# ---------------------------------------------------------------------------
# Rate limiter
# ---------------------------------------------------------------------------

class _RateLimiter:
    def __init__(self, max_calls: int, period: float = 60.0):
        self.max_calls = max_calls
        self.period = period
        self.calls: list[float] = []

    def wait(self):
        now = time.time()
        self.calls = [c for c in self.calls if now - c < self.period]
        if len(self.calls) >= self.max_calls:
            sleep_time = self.period - (now - self.calls[0])
            if sleep_time > 0:
                logger.debug(f"Rate limit: waiting {sleep_time:.1f}s")
                time.sleep(sleep_time)
        self.calls.append(time.time())


_limiter = _RateLimiter(MAX_CALLS_PER_MINUTE)


def _base_url() -> str:
    if GECKO_API_KEY:
        return "https://pro-api.coingecko.com/api/v3/onchain/networks"
    return "https://api.geckoterminal.com/api/v2/networks"


def _headers() -> dict:
    h = {"Accept": "application/json"}
    if GECKO_API_KEY:
        h["x-cg-pro-api-key"] = GECKO_API_KEY
    return h


def _get(url: str, params: dict | None = None):
    """Rate-limited GET with retry."""
    for attempt in range(3):
        try:
            _limiter.wait()
            resp = requests.get(url, params=params, headers=_headers(), timeout=30)
            if resp.status_code == 429:
                wait = float(resp.headers.get("X-RateLimit-Reset-After", 10))
                logger.warning(f"429 rate limit, waiting {wait:.0f}s")
                time.sleep(wait)
                continue
            if resp.status_code in (401, 403):
                logger.error(f"API auth error: {resp.status_code}")
                return None
            resp.raise_for_status()
            return resp
        except requests.RequestException as e:
            logger.error(f"API error (attempt {attempt + 1}/3): {e}")
    return None


# ---------------------------------------------------------------------------
# Pool discovery
# ---------------------------------------------------------------------------

def discover_pools(include_network_trending: bool = False) -> list[dict]:
    """Fetch trending pools from GeckoTerminal.

    Returns list of dicts with keys:
        token_address, pool_address, token_name, network,
        liquidity, market_cap, volume_24h, age_hours
    """
    base = _base_url()
    all_pools: dict[tuple, dict] = {}

    urls = [f"{base}/trending_pools"]
    if include_network_trending:
        urls += [f"{base}/{net}/trending_pools" for net in NETWORKS]

    now = datetime.datetime.utcnow()
    for url in urls:
        for page in range(1, MAX_PAGES + 1):
            resp = _get(url, params={"page": page})
            if resp is None:
                break
            data = resp.json()
            items = data.get("data", [])
            if not items:
                break

            for pool in items:
                try:
                    attr = pool.get("attributes", {})
                    rels = pool.get("relationships", {})

                    base_token = rels.get("base_token", {}).get("data", {})
                    base_id = base_token.get("id", "")
                    network = base_id.split("_")[0] if base_id else ""
                    token_addr = base_id.split("_", 1)[-1] if base_id else ""
                    pool_addr = attr.get("address", "")
                    name = attr.get("name", "").split("/")[0].strip()

                    if not token_addr or not pool_addr:
                        continue

                    created = attr.get("pool_created_at")
                    if created:
                        created_dt = datetime.datetime.strptime(created, "%Y-%m-%dT%H:%M:%SZ")
                        age_hours = int((now - created_dt).total_seconds() / 3600)
                    else:
                        age_hours = 9999

                    info = {
                        "token_address": token_addr,
                        "pool_address": pool_addr,
                        "token_name": name,
                        "network": network,
                        "liquidity": float(attr.get("reserve_in_usd", 0)),
                        "market_cap": float(attr.get("fdv_usd", 0)),
                        "volume_24h": float(attr.get("volume_usd", {}).get("h24", 0)),
                        "age_hours": age_hours,
                    }
                    key = (token_addr, network)
                    all_pools[key] = info
                    logger.debug(f"  {name} ({network}) mcap=${info['market_cap']:,.0f}")

                except Exception as e:
                    logger.error(f"Error parsing pool: {e}")

    logger.info(f"Discovered {len(all_pools)} unique trending pools")
    return list(all_pools.values())


# ---------------------------------------------------------------------------
# OHLCV data
# ---------------------------------------------------------------------------

def fetch_ohlcv(pool_address: str, network: str) -> pd.DataFrame:
    """Fetch hourly OHLCV candles for a pool. Returns DataFrame with OHLCV columns."""
    base = _base_url()
    url = f"{base}/{network}/pools/{pool_address}/ohlcv/hour"
    params = {
        "aggregate": 1,
        "before_timestamp": int(datetime.datetime.now().timestamp()),
        "limit": MAX_CANDLES,
        "currency": "usd",
    }

    resp = _get(f"{url}?{urlencode(params)}")
    if resp is None:
        return pd.DataFrame()

    try:
        ohlcv = resp.json()["data"]["attributes"]["ohlcv_list"]
        df = pd.DataFrame(ohlcv, columns=["datetime", "Open", "High", "Low", "Close", "Volume"])
        df["datetime"] = pd.to_datetime(df["datetime"], unit="s")
        df.set_index("datetime", inplace=True)
        return df.sort_index()
    except Exception as e:
        logger.error(f"Error parsing OHLCV for {pool_address}: {e}")
        return pd.DataFrame()
