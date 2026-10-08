"""MongoDB operations for Binance signal storage.

Stores signals in a separate collection from top-token-bot so both
can share the same Atlas cluster but with different data.

Falls back gracefully if MONGO_URI is not configured.
"""

import os
from datetime import datetime, timezone
from pathlib import Path

# Load .env (always prefer .env file for MONGO_URI etc - overwrites empty env vars)
_env_path = Path(__file__).resolve().parent / ".env"
if _env_path.exists():
    with open(_env_path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key, value = key.strip(), value.strip().strip("'\"")
            if key and value:
                os.environ[key] = value

MONGO_URI = os.getenv("MONGO_URI", "")
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "binance-signals")

_db = None


def _get_db():
    """Lazy-connect to MongoDB. Returns db handle or None."""
    global _db
    if _db is not None:
        return _db
    if not MONGO_URI:
        return None
    try:
        from pymongo import MongoClient
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        client.admin.command("ping")
        _db = client[MONGO_DB_NAME]
        return _db
    except Exception as e:
        print(f"[db] MongoDB connection failed: {e}")
        return None


def is_mongo_configured() -> bool:
    """Return True if MongoDB is connected. Use for startup health check."""
    return get_signals_collection() is not None


def get_signals_collection():
    db = _get_db()
    return db["signals"] if db is not None else None


def get_tracker_signals_collection():
    """Tracker signals (all LONG/SHORT scanner output, same as Slack)."""
    db = _get_db()
    return db["tracker_signals"] if db is not None else None


def get_alerts_collection():
    """Alerts collection (caution exits, late entries, trailing stops)."""
    db = _get_db()
    return db["alerts"] if db is not None else None


def _infer_signal_type(reason: str) -> str:
    """Infer signal type from reason string."""
    r = reason.lower()
    if "exhaustion" in r:
        return "EXHAUSTION"
    if "vol window" in r or "atr_ratio" in r or "volatility" in r:
        return "VOL_WINDOW"
    return "TRENDING"


# ---------------------------------------------------------------------------
# Insert signal (trade open)
# ---------------------------------------------------------------------------

def insert_signal(coin: str, timeframe: str, result: dict, *, size: float = None,
                  position: dict = None, late_entry: dict = None) -> object:
    """Insert a LONG/SHORT signal into MongoDB.

    Args:
        coin: e.g. "ZEC"
        timeframe: e.g. "15m"
        result: signal result dict from evaluate_signals()
        size: position size (optional)
        position: full position dict for size/highest_price (optional, overrides size)

    Returns:
        inserted_id or None
    """
    col = get_signals_collection()
    if col is None:
        print("[db] insert_signal skipped: MongoDB not connected")
        return None

    indicators = result.get("indicators", {})
    # Market context (external indicators)
    mkt = result.get("market_context", {})

    doc = {
        "coin": coin.upper(),
        "timeframe": timeframe,
        "signal": result["signal"],
        "strength": result.get("strength", 0),
        "regime": result.get("regime", "UNKNOWN"),
        "close": result.get("close"),
        "stop_loss": result.get("stop_loss"),
        "take_profit": result.get("take_profit"),
        "reason": result.get("reason", ""),
        "adx": result.get("adx"),
        "rsi": indicators.get("rsi"),
        "atr": indicators.get("atr"),
        "atr_ratio": indicators.get("atr_ratio"),
        "volume_ratio": indicators.get("volume_ratio"),
        "ema_8": indicators.get("ema_8"),
        "ema_21": indicators.get("ema_21"),
        "vwap": indicators.get("vwap"),
        "time": datetime.now(timezone.utc),
        # Market context
        "fear_greed": mkt.get("fear_greed"),
        "fear_greed_label": mkt.get("fear_greed_label"),
        "fg_avg_7d": mkt.get("fg_avg_7d"),
        "fg_trend": mkt.get("fg_trend"),
        "funding_rate": mkt.get("funding_rate"),
        "long_short_ratio": mkt.get("long_short_ratio"),
        "open_interest_usd": mkt.get("oi_value_usd"),
        "oi_trend": mkt.get("oi_trend"),
        "oi_change_8h_pct": mkt.get("oi_change_8h_pct"),
        "market_strength_adj": mkt.get("strength_adj", 0),
        "signal_type": _infer_signal_type(result.get("reason", "")),
        "late_entry": late_entry,
        # Trade tracking (filled manually or by future automation)
        "entry_price": result.get("close"),
        "exit_price": None,
        "exit_time": None,
        "exit_reason": None,
        "pnl": None,
        "size": position.get("size", size) if position else size,
        "highest_price": position.get("best_price") if position else None,
        "current_price": result.get("close"),
    }
    try:
        r = col.insert_one(doc)
        return r.inserted_id
    except Exception as e:
        print(f"[db] MongoDB insert error: {e}")
        return None


def insert_tracker_signal(coin: str, timeframe: str, result: dict,
                          *, late_entry: dict = None) -> object:
    """Insert a tracker signal (all LONG/SHORT from scanner, same as Slack).
    Used for dashboard Signals view; trades go to insert_signal."""
    col = get_tracker_signals_collection()
    if col is None:
        return None
    indicators = result.get("indicators", {})
    mkt = result.get("market_context", {})
    doc = {
        "coin": coin.upper(),
        "timeframe": timeframe,
        "signal": result["signal"],
        "strength": result.get("strength", 0),
        "regime": result.get("regime", "UNKNOWN"),
        "close": result.get("close"),
        "stop_loss": result.get("stop_loss"),
        "take_profit": result.get("take_profit"),
        "reason": result.get("reason", ""),
        "adx": result.get("adx"),
        "rsi": indicators.get("rsi"),
        "atr": indicators.get("atr"),
        "ema_8": indicators.get("ema_8"),
        "ema_21": indicators.get("ema_21"),
        "vwap": indicators.get("vwap"),
        "time": datetime.now(timezone.utc),
        "fear_greed": mkt.get("fear_greed"),
        "fear_greed_label": mkt.get("fear_greed_label"),
        "fg_avg_7d": mkt.get("fg_avg_7d"),
        "fg_trend": mkt.get("fg_trend"),
        "funding_rate": mkt.get("funding_rate"),
        "long_short_ratio": mkt.get("long_short_ratio"),
        "open_interest_usd": mkt.get("oi_value_usd"),
        "oi_trend": mkt.get("oi_trend"),
        "oi_change_8h_pct": mkt.get("oi_change_8h_pct"),
        "market_strength_adj": mkt.get("strength_adj", 0),
        "signal_type": _infer_signal_type(result.get("reason", "")),
        "late_entry": late_entry,
    }
    try:
        r = col.insert_one(doc)
        return r.inserted_id
    except Exception as e:
        print(f"[db] MongoDB tracker insert error: {e}")
        return None


def get_recent_signals(coin: str = None, timeframe: str = None,
                       limit: int = 50) -> list:
    """Get recent signals, optionally filtered by coin/timeframe."""
    col = get_signals_collection()
    if col is None:
        return []
    query = {}
    if coin:
        query["coin"] = coin.upper()
    if timeframe:
        query["timeframe"] = timeframe
    try:
        return list(col.find(query).sort("time", -1).limit(limit))
    except Exception as e:
        print(f"[db] MongoDB query error: {e}")
        return []


def ensure_open_trade_in_db(coin: str, timeframe: str, position: dict) -> bool:
    """Ensure an open position exists in signals collection (for resumed positions).
    Inserts only if no open signal for (coin, tf) exists. Returns True if synced."""
    col = get_signals_collection()
    if col is None:
        return False
    existing = col.find_one(
        {"coin": coin.upper(), "timeframe": timeframe, "exit_price": None},
        {"_id": 1},
    )
    if existing:
        return True
    doc = {
        "coin": coin.upper(),
        "timeframe": timeframe,
        "signal": position.get("direction", "LONG"),
        "strength": 0,
        "regime": position.get("regime", "UNKNOWN"),
        "close": position.get("entry_price"),
        "entry_price": position.get("entry_price"),
        "stop_loss": position.get("stop_loss"),
        "take_profit": position.get("take_profit"),
        "reason": "(resumed)",
        "time": datetime.now(timezone.utc),
        "exit_price": None,
        "exit_time": None,
        "exit_reason": None,
        "pnl": None,
        "size": position.get("size"),
        "highest_price": position.get("best_price"),
        "current_price": position.get("entry_price"),
    }
    try:
        col.insert_one(doc)
        return True
    except Exception as e:
        print(f"[db] ensure_open_trade insert error: {e}")
        return False


def update_open_trade_prices(coin: str, timeframe: str, position: dict,
                             current_price: float, *,
                             caution_level: str = None) -> bool:
    """Update an open trade with latest highest_price, current_price, size."""
    col = get_signals_collection()
    if col is None:
        return False
    update = {}
    if position.get("best_price") is not None:
        update["highest_price"] = position["best_price"]
    if current_price is not None:
        update["current_price"] = current_price
    if position.get("size") is not None:
        update["size"] = position["size"]
    if position.get("trailing_active"):
        update["trailing_active"] = True
    if caution_level:
        update["caution_level"] = caution_level
    if not update:
        return True
    try:
        col.update_one(
            {"coin": coin.upper(), "timeframe": timeframe, "exit_price": None},
            {"$set": update},
        )
        return True
    except Exception as e:
        print(f"[db] update_open_trade_prices error: {e}")
        return False


def get_open_signals() -> list:
    """Get signals that haven't been closed yet (no exit_price)."""
    col = get_signals_collection()
    if col is None:
        return []
    try:
        return list(col.find({"exit_price": None}).sort("time", -1))
    except Exception as e:
        print(f"[db] MongoDB query error: {e}")
        return []


def close_signal(signal_id, exit_price: float, exit_reason: str = "MANUAL",
                pnl: float = None, highest_price: float = None):
    """Close an open signal with exit price."""
    col = get_signals_collection()
    if col is None:
        return
    try:
        from bson import ObjectId
        update = {
            "exit_price": exit_price,
            "exit_time": datetime.now(timezone.utc),
            "exit_reason": exit_reason,
        }
        if pnl is not None:
            update["pnl"] = pnl
        if highest_price is not None:
            update["highest_price"] = highest_price
        col.update_one(
            {"_id": ObjectId(signal_id) if isinstance(signal_id, str) else signal_id},
            {"$set": update},
        )
    except Exception as e:
        print(f"[db] MongoDB close error: {e}")


def close_signal_by_coin_tf(coin: str, timeframe: str, exit_price: float,
                           exit_reason: str = "MANUAL", pnl: float = None,
                           highest_price: float = None):
    """Close the most recent open signal for (coin, timeframe)."""
    col = get_signals_collection()
    if col is None:
        return
    try:
        doc = col.find_one(
            {"coin": coin.upper(), "timeframe": timeframe, "exit_price": None},
            sort=[("time", -1)],
        )
        if doc:
            close_signal(doc["_id"], exit_price, exit_reason, pnl=pnl,
                        highest_price=highest_price)
    except Exception as e:
        print(f"[db] MongoDB close by coin/tf error: {e}")


def insert_alert(coin: str, timeframe: str, alert_type: str, level: str,
                 message: str, *, direction: str = None,
                 close_price: float = None, entry_price: float = None,
                 extra: dict = None) -> object:
    """Insert an alert (caution_exit, late_entry, trailing_stop) into MongoDB."""
    col = get_alerts_collection()
    if col is None:
        return None
    doc = {
        "coin": coin.upper(),
        "timeframe": timeframe,
        "alert_type": alert_type,
        "level": level,
        "message": message,
        "direction": direction,
        "close_price": close_price,
        "entry_price": entry_price,
        "time": datetime.now(timezone.utc),
    }
    if extra:
        doc.update(extra)
    try:
        r = col.insert_one(doc)
        return r.inserted_id
    except Exception as e:
        print(f"[db] Alert insert error: {e}")
        return None


def ensure_indexes():
    """Create indexes for efficient queries."""
    col = get_signals_collection()
    if col is None:
        return
    try:
        col.create_index([("time", -1)])
        col.create_index([("coin", 1), ("timeframe", 1), ("time", -1)])
        col.create_index([("exit_price", 1)])  # for open signals query
    except Exception as e:
        print(f"[db] Index creation error: {e}")

    tr_col = get_tracker_signals_collection()
    if tr_col is not None:
        try:
            tr_col.create_index([("time", -1)])
            tr_col.create_index([("coin", 1), ("timeframe", 1), ("time", -1)])
        except Exception as e:
            print(f"[db] Tracker index error: {e}")

    al_col = get_alerts_collection()
    if al_col is not None:
        try:
            al_col.create_index([("time", -1)])
            al_col.create_index([("coin", 1), ("alert_type", 1), ("time", -1)])
        except Exception as e:
            print(f"[db] Alerts index error: {e}")

    # Position + engine state indexes
    pos_col = get_positions_collection()
    if pos_col is not None:
        try:
            pos_col.create_index([("coin", 1), ("timeframe", 1)], unique=True)
        except Exception as e:
            print(f"[db] Position index error: {e}")

    eng_col = _get_collection("engine_states")
    if eng_col is not None:
        try:
            eng_col.create_index([("coin", 1), ("timeframe", 1)], unique=True)
        except Exception as e:
            print(f"[db] Engine state index error: {e}")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_collection(name: str):
    """Get a named collection from the DB."""
    db = _get_db()
    return db[name] if db is not None else None


# ---------------------------------------------------------------------------
# Positions (open paper-trading positions, one per coin+timeframe)
# ---------------------------------------------------------------------------

def get_positions_collection():
    return _get_collection("positions")


def upsert_position(coin: str, timeframe: str, position: dict):
    """Insert or update an open position in MongoDB."""
    col = get_positions_collection()
    if col is None:
        return
    doc = {
        "coin": coin.upper(),
        "timeframe": timeframe,
        **position,
        "updated_at": datetime.now(timezone.utc),
    }
    try:
        col.update_one(
            {"coin": coin.upper(), "timeframe": timeframe},
            {"$set": doc},
            upsert=True,
        )
    except Exception as e:
        print(f"[db] Position upsert error: {e}")


def remove_position(coin: str, timeframe: str):
    """Remove a closed position from MongoDB."""
    col = get_positions_collection()
    if col is None:
        return
    try:
        col.delete_one({"coin": coin.upper(), "timeframe": timeframe})
    except Exception as e:
        print(f"[db] Position remove error: {e}")


def get_all_positions() -> list:
    """Get all open positions (for restart resumption)."""
    col = get_positions_collection()
    if col is None:
        return []
    try:
        return list(col.find())
    except Exception as e:
        print(f"[db] Position query error: {e}")
        return []


# ---------------------------------------------------------------------------
# Engine states (full PaperEngine state per coin+timeframe for resumption)
# ---------------------------------------------------------------------------

def save_engine_state(coin: str, timeframe: str, state: dict):
    """Persist full engine state to MongoDB for restart resumption."""
    col = _get_collection("engine_states")
    if col is None:
        return
    doc = {
        "coin": coin.upper(),
        "timeframe": timeframe,
        "state": state,
        "updated_at": datetime.now(timezone.utc),
    }
    try:
        col.update_one(
            {"coin": coin.upper(), "timeframe": timeframe},
            {"$set": doc},
            upsert=True,
        )
    except Exception as e:
        print(f"[db] Engine state save error: {e}")


def load_engine_state(coin: str, timeframe: str) -> dict:
    """Load engine state from MongoDB. Returns state dict or empty dict."""
    col = _get_collection("engine_states")
    if col is None:
        return {}
    try:
        doc = col.find_one({"coin": coin.upper(), "timeframe": timeframe})
        if doc and "state" in doc:
            return doc["state"]
        return {}
    except Exception as e:
        print(f"[db] Engine state load error: {e}")
        return {}
