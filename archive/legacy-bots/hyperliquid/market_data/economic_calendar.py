"""Economic calendar gate — skip GOLD/SILVER entries near high-impact events.

Uses Finnhub free API (requires FINNHUB_API_KEY env var, optional).
Falls back gracefully if no API key or API is down.

Gold and silver are macro-driven: Fed decisions, CPI, NFP, PPI cause
large sudden moves that invalidate technical signals.
"""

import os
import time
import requests
from datetime import datetime, timedelta, timezone
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

FINNHUB_API_KEY = os.environ.get("FINNHUB_API_KEY", "")
FINNHUB_URL = "https://finnhub.io/api/v1/calendar/economic"

# High-impact events that affect gold/silver
HIGH_IMPACT_KEYWORDS = [
    "Federal Reserve", "FOMC", "Fed Rate", "Interest Rate Decision",
    "CPI", "Consumer Price Index", "PPI", "Producer Price",
    "Nonfarm Payroll", "NFP", "GDP", "PCE", "Inflation",
    "Treasury", "Yield Curve", "DXY",
]

_cache = {}
_CACHE_TTL = 3600  # 1 hour


def _has_high_impact_keyword(event_name: str) -> bool:
    return any(kw.lower() in event_name.lower() for kw in HIGH_IMPACT_KEYWORDS)


def fetch_upcoming_events(hours_ahead: int = 6) -> list:
    """Fetch upcoming high-impact US economic events within next N hours.

    Returns list of event dicts. Empty list if no API key or no events.
    """
    if not FINNHUB_API_KEY:
        return []

    cache_key = "eco_calendar"
    entry = _cache.get(cache_key)
    if entry and time.time() - entry["ts"] < _CACHE_TTL:
        return entry["data"]

    now = datetime.now(timezone.utc)
    tomorrow = now + timedelta(days=1)

    try:
        resp = requests.get(
            FINNHUB_URL,
            params={
                "token": FINNHUB_API_KEY,
                "from": now.strftime("%Y-%m-%d"),
                "to": tomorrow.strftime("%Y-%m-%d"),
            },
            timeout=10,
        )
        resp.raise_for_status()
        events = resp.json().get("economicCalendar", [])
        high_impact = [
            e for e in events
            if e.get("impact") == "high"
            and e.get("country") == "US"
            and _has_high_impact_keyword(e.get("event", ""))
        ]
        _cache[cache_key] = {"data": high_impact, "ts": time.time()}
        return high_impact
    except Exception:
        return []


def should_skip_entry(hours_window: int = 4) -> tuple:
    """Check if we should skip a GOLD/SILVER trade entry due to upcoming event.

    Returns (should_skip: bool, reason: str).
    """
    events = fetch_upcoming_events(hours_ahead=hours_window)
    if not events:
        return False, ""

    now = datetime.now(timezone.utc)
    for event in events:
        event_ts = event.get("time", 0)
        if not event_ts:
            continue
        event_time = datetime.fromtimestamp(event_ts, tz=timezone.utc)
        hours_away = abs((event_time - now).total_seconds()) / 3600
        if hours_away <= hours_window:
            return True, f"High-impact event in {hours_away:.1f}h: {event.get('event', 'Unknown')}"

    return False, ""
