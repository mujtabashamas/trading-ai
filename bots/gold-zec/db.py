"""MongoDB operations for Gold+ZEC signal storage.

Writes to instrument-specific databases:
  - GOLD -> gold-gc-signals (Yahoo GC=F scanner, separate from flx:GOLD)
  - ZEC  -> binance-signals (dashboard: /api/binance/signals)

Same document schema as existing bots.
"""

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Load .env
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

# DB handles keyed by db name
_dbs = {}


def _get_db(db_name):
    global _dbs
    if db_name in _dbs:
        return _dbs[db_name]
    if not MONGO_URI:
        return None
    try:
        from pymongo import MongoClient
        tls_options = {}
        if MONGO_URI.startswith("mongodb+srv://") or "tls=true" in MONGO_URI.lower():
            import certifi
            tls_options["tlsCAFile"] = certifi.where()
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000, **tls_options)
        client.admin.command("ping")
        _dbs[db_name] = client[db_name]
        return _dbs[db_name]
    except Exception as e:
        print(f"[db] MongoDB connection failed ({db_name}): {e}")
        return None


def _get_db_for_coin(coin):
    """Route coin to the correct database."""
    from strategy.config import COIN_DB_MAP
    db_name = COIN_DB_MAP.get(coin.upper(), "hl-signals")
    return _get_db(db_name)


def _infer_signal_type(result):
    r = result.get("reason", "").lower()
    strategy = result.get("strategy_id", "")
    if strategy.startswith("gold-"):
        return "GOLD_SESSION"
    if "breakout" in r:
        return "BREAKOUT"
    if "range reversion" in r:
        return "RANGE_REVERSION"
    if "trend continuation" in r:
        return "TREND_CONTINUATION"
    return "TRENDING"


def insert_tracker_signal(coin, timeframe, result):
    """Insert a tracker signal into the correct DB for dashboard display."""
    db = _get_db_for_coin(coin)
    if db is None:
        return None
    col = db["tracker_signals"]
    indicators = result.get("indicators", {})
    doc = {
        "coin": coin.upper(),
        "strategy_id": result.get("strategy_id"),
        "data_source": "Yahoo Finance GC=F" if coin.upper() == "GOLD" else "Binance USDⓈ-M Futures ZECUSDT",
        "timeframe": timeframe,
        "candle_open_time": result.get("candle_open_time"),
        "candle_close_time": result.get("candle_close_time"),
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
        "ema_55": indicators.get("ema_55"),
        "time": datetime.now(timezone.utc),
        "signal_type": _infer_signal_type(result),
    }
    try:
        r = col.insert_one(doc)
        return r.inserted_id
    except Exception as e:
        print(f"[db] MongoDB tracker insert error: {e}")
        return None


def insert_market_candles(coin, timeframe, candles):
    """Persist new, completed source candles for the dashboard's Gold fallback."""
    if candles is None or candles.empty:
        return 0
    db = _get_db_for_coin(coin)
    if db is None:
        return 0
    try:
        from pymongo import UpdateOne

        collection = db["market_candles"]
        latest = collection.find_one(
            {"coin": coin.upper(), "timeframe": timeframe},
            sort=[("open_time", -1)],
            projection={"open_time": 1},
        )
        latest_time = latest.get("open_time") if latest else None
        now = datetime.now(timezone.utc)
        retention_days = {"5m": 30, "15m": 90, "1h": 730, "4h": 730}.get(timeframe, 30)
        operations = []
        for row in candles.itertuples(index=False):
            opened = row.open_time.to_pydatetime() if hasattr(row.open_time, "to_pydatetime") else row.open_time
            if opened.tzinfo is None:
                opened = opened.replace(tzinfo=timezone.utc)
            if latest_time is not None and latest_time.tzinfo is None:
                latest_time = latest_time.replace(tzinfo=timezone.utc)
            if latest_time is not None and opened <= latest_time:
                continue
            closed = row.close_time.to_pydatetime() if hasattr(row.close_time, "to_pydatetime") else row.close_time
            expires_at = opened + timedelta(days=retention_days)
            operations.append(UpdateOne(
                {"coin": coin.upper(), "timeframe": timeframe, "open_time": opened},
                {"$setOnInsert": {
                    "coin": coin.upper(),
                    "timeframe": timeframe,
                    "source": "Yahoo Finance GC=F",
                    "open_time": opened,
                    "close_time": closed,
                    "open": float(row.open),
                    "high": float(row.high),
                    "low": float(row.low),
                    "close": float(row.close),
                    "volume": float(row.volume),
                    "stored_at": now,
                    "expires_at": expires_at,
                }},
                upsert=True,
            ))
        if not operations:
            return 0
        return collection.bulk_write(operations, ordered=False).upserted_count
    except Exception as e:
        print(f"[db] Market candle cache insert error ({coin} {timeframe}): {e}")
        return 0


def insert_signal(coin, timeframe, result, size=None, position=None):
    """Insert a trade signal into the correct DB."""
    db = _get_db_for_coin(coin)
    if db is None:
        print("[db] insert_signal skipped: MongoDB not connected")
        return None
    col = db["signals"]
    indicators = result.get("indicators", {})
    doc = {
        "coin": coin.upper(),
        "timeframe": timeframe,
        "strategy_id": result.get("strategy_id"),
        "data_source": "Yahoo Finance GC=F" if coin.upper() == "GOLD" else "Binance USDⓈ-M Futures ZECUSDT",
        "candle_open_time": result.get("candle_open_time"),
        "candle_close_time": result.get("candle_close_time"),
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
        "ema_55": indicators.get("ema_55"),
        "time": datetime.now(timezone.utc),
        "signal_type": _infer_signal_type(result),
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


def close_signal_by_coin_tf(coin, timeframe, exit_price, exit_reason="MANUAL",
                            pnl=None, highest_price=None):
    db = _get_db_for_coin(coin)
    if db is None:
        return
    col = db["signals"]
    try:
        doc = col.find_one(
            {"coin": coin.upper(), "timeframe": timeframe, "exit_price": None},
            sort=[("time", -1)],
        )
        if doc:
            update = {
                "exit_price": exit_price,
                "exit_time": datetime.now(timezone.utc),
                "exit_reason": exit_reason,
            }
            if pnl is not None:
                update["pnl"] = pnl
            if highest_price is not None:
                update["highest_price"] = highest_price
            col.update_one({"_id": doc["_id"]}, {"$set": update})
    except Exception as e:
        print(f"[db] MongoDB close error: {e}")


def ensure_indexes():
    """Create indexes on both databases."""
    from strategy.config import COIN_DB_MAP
    for coin, db_name in COIN_DB_MAP.items():
        db = _get_db(db_name)
        if db is None:
            continue
        try:
            db["signals"].create_index([("time", -1)])
            db["signals"].create_index([("coin", 1), ("timeframe", 1), ("time", -1)])
            db["signals"].create_index([("exit_price", 1)])
            db["tracker_signals"].create_index([("time", -1)])
            db["tracker_signals"].create_index([("coin", 1), ("timeframe", 1), ("time", -1)])
            db["market_candles"].create_index([("coin", 1), ("timeframe", 1), ("open_time", 1)], unique=True)
            db["market_candles"].create_index([("expires_at", 1)], expireAfterSeconds=0)
            print(f"[db] Indexes ensured for {db_name}")
        except Exception as e:
            print(f"[db] Index error ({db_name}): {e}")


def is_connected():
    """Check if MongoDB is reachable."""
    from strategy.config import COIN_DB_MAP
    for db_name in set(COIN_DB_MAP.values()):
        if _get_db(db_name) is None:
            return False
    return True
