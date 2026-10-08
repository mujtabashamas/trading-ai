"""MongoDB operations for signal storage.

Uses the same schema as the original trading-signals-backend so the
existing ms-top-dev dashboard can read from the same collection.

Falls back to JSON file if MONGO_URI is not configured.
"""

from datetime import datetime, timezone
from config import logger, MONGO_URI, MONGO_DB_NAME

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
        logger.info(f"MongoDB connected: {MONGO_DB_NAME}")
        return _db
    except Exception as e:
        logger.error(f"MongoDB connection failed: {e}")
        return None


def get_signals_collection():
    db = _get_db()
    return db["signals"] if db is not None else None


# ---------------------------------------------------------------------------
# CRUD — matches original schema for dashboard compatibility
# ---------------------------------------------------------------------------

def insert_signal(token: dict, price: float, reason: str):
    """Insert a buy signal into MongoDB."""
    col = get_signals_collection()
    if col is None:
        return None

    doc = {
        "signal_type": "buy",
        "token_name": token["token_name"],
        "token_address": token["token_address"],
        "network": token["network"],
        "pool_address": token["pool_address"],
        "liquidity": token["liquidity"],
        "market_cap": token["market_cap"],
        "volume_24h": token["volume_24h"],
        "age_hours": token["age_hours"],
        "time": datetime.now(timezone.utc),
        "price_at_entry": price,
        "highest_high_since_entry": price,
        "closed_at_time": None,
        "closed_at_price": None,
        "backfill": False,
        "signal_reason": reason,
    }
    try:
        result = col.insert_one(doc)
        logger.debug(f"MongoDB: inserted signal {result.inserted_id}")
        return result.inserted_id
    except Exception as e:
        logger.error(f"MongoDB insert error: {e}")
        return None


def get_open_signals() -> list[dict]:
    """Get all open (unclosed) signals."""
    col = get_signals_collection()
    if col is None:
        return []
    try:
        return list(col.find({"closed_at_time": None}).sort("time", -1))
    except Exception as e:
        logger.error(f"MongoDB query error: {e}")
        return []


def close_signal(token_address: str, network: str, exit_price: float,
                  pnl_pct: float = None, exit_reason: str = None):
    """Close an open signal with exit price, PnL, and reason.

    Args:
        token_address: Token contract address
        network: Network name (e.g., 'solana', 'base')
        exit_price: Exit price
        pnl_pct: PnL percentage (calculated as ((exit - entry) / entry) * 100)
        exit_reason: Reason for exit (e.g., 'Stop-loss', 'Trailing stop', 'Strategy sell')
    """
    col = get_signals_collection()
    if col is None:
        return
    try:
        update_fields = {
            "closed_at_time": datetime.now(timezone.utc),
            "closed_at_price": exit_price,
        }

        # Add PnL if provided, otherwise calculate from entry price
        if pnl_pct is not None:
            update_fields["exit_pnl"] = pnl_pct
        else:
            # Calculate PnL from stored entry price
            signal = col.find_one(
                {"token_address": token_address, "network": network, "closed_at_time": None}
            )
            if signal and "price_at_entry" in signal:
                entry = signal["price_at_entry"]
                if entry > 0:
                    calculated_pnl = ((exit_price - entry) / entry) * 100
                    update_fields["exit_pnl"] = calculated_pnl

        # Add exit reason if provided
        if exit_reason:
            update_fields["exit_reason"] = exit_reason

        col.update_one(
            {"token_address": token_address, "network": network, "closed_at_time": None},
            {"$set": update_fields},
        )
    except Exception as e:
        logger.error(f"MongoDB close error: {e}")


def update_highest_high(token_address: str, network: str, price: float):
    """Update highest high if price exceeds current value."""
    col = get_signals_collection()
    if col is None:
        return
    try:
        col.update_one(
            {
                "token_address": token_address,
                "network": network,
                "closed_at_time": None,
                "highest_high_since_entry": {"$lt": price},
            },
            {"$set": {"highest_high_since_entry": price}},
        )
    except Exception as e:
        logger.error(f"MongoDB update error: {e}")


def has_open_signal(token_address: str, network: str) -> bool:
    """Check if there's already an open signal for this token."""
    col = get_signals_collection()
    if col is None:
        return False
    try:
        return col.count_documents(
            {"token_address": token_address, "network": network, "closed_at_time": None}
        ) > 0
    except Exception as e:
        logger.error(f"MongoDB query error: {e}")
        return False
