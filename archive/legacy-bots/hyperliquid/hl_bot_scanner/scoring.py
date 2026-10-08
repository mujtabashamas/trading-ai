"""Score wallets for bot-like trading behavior on ZEC."""
import statistics
from datetime import datetime, timezone


def score_frequency(fills: list) -> tuple[float, float]:
    """Score based on trades per day. Returns (score 0-100, trades_per_day)."""
    if len(fills) < 2:
        return 0.0, 0.0

    times = sorted(f["time"] / 1000 for f in fills)  # ms to seconds
    span_days = max((times[-1] - times[0]) / 86400, 1)
    trades_per_day = len(fills) / span_days

    # 5+ trades/day = 50, 20+ = 80, 50+ = 100
    if trades_per_day >= 50:
        score = 100
    elif trades_per_day >= 20:
        score = 80 + (trades_per_day - 20) / 30 * 20
    elif trades_per_day >= 5:
        score = 50 + (trades_per_day - 5) / 15 * 30
    else:
        score = trades_per_day / 5 * 50

    return min(score, 100), trades_per_day


def score_win_rate(fills: list) -> tuple[float, float]:
    """Score based on % of profitable trades. Returns (score 0-100, win_rate)."""
    pnl_values = []
    for f in fills:
        pnl = f.get("closedPnl")
        if pnl is not None:
            try:
                pnl_values.append(float(pnl))
            except (ValueError, TypeError):
                continue

    if not pnl_values:
        return 0.0, 0.0

    wins = sum(1 for p in pnl_values if p > 0)
    win_rate = wins / len(pnl_values)

    # Direct mapping: win_rate * 100 = score
    return min(win_rate * 100, 100), win_rate


def score_patterns(fills: list) -> tuple[float, str, float, float]:
    """Score based on regularity of timing and sizing.
    Returns (score 0-100, pattern_type, avg_interval_min, size_consistency).
    """
    if len(fills) < 3:
        return 0.0, "insufficient_data", 0.0, 0.0

    # Timing regularity
    times = sorted(f["time"] for f in fills)
    intervals = [(times[i+1] - times[i]) / 60000 for i in range(len(times)-1)]  # minutes

    avg_interval = statistics.mean(intervals) if intervals else 0
    interval_stdev = statistics.stdev(intervals) if len(intervals) > 1 else float("inf")
    interval_cv = (interval_stdev / avg_interval) if avg_interval > 0 else float("inf")

    # Lower CV = more regular timing (CV < 0.3 is very regular)
    timing_score = max(0, 100 - interval_cv * 100) if interval_cv < 1 else 0

    # Size regularity
    sizes = []
    for f in fills:
        try:
            sizes.append(abs(float(f.get("sz", 0))))
        except (ValueError, TypeError):
            continue

    if len(sizes) > 1:
        avg_size = statistics.mean(sizes)
        size_stdev = statistics.stdev(sizes)
        size_cv = (size_stdev / avg_size) if avg_size > 0 else float("inf")
        size_score = max(0, 100 - size_cv * 100) if size_cv < 1 else 0
        size_consistency = max(0, 1 - size_cv)
    else:
        size_score = 0
        size_consistency = 0

    # Combined pattern score
    pattern_score = (timing_score * 0.6 + size_score * 0.4)

    # Determine pattern type
    if timing_score > 60 and size_score > 60:
        pattern_type = "fixed_interval_fixed_size"
    elif timing_score > 60:
        pattern_type = "fixed_interval"
    elif size_score > 60:
        pattern_type = "fixed_size"
    elif pattern_score > 30:
        pattern_type = "semi_regular"
    else:
        pattern_type = "irregular"

    return min(pattern_score, 100), pattern_type, avg_interval, size_consistency


def score_wallet(fills: list) -> dict:
    """Compute overall bot score for a wallet's fills.
    Returns dict with all scoring details.
    """
    freq_score, trades_per_day = score_frequency(fills)
    win_score, win_rate = score_win_rate(fills)
    pattern_score, pattern_type, avg_interval, size_consistency = score_patterns(fills)

    bot_score = (freq_score * 0.3) + (win_score * 0.3) + (pattern_score * 0.4)

    # Total PnL
    total_pnl = 0.0
    for f in fills:
        try:
            total_pnl += float(f.get("closedPnl", 0))
        except (ValueError, TypeError):
            continue

    # Average trade size
    sizes = []
    for f in fills:
        try:
            sizes.append(abs(float(f.get("sz", 0))))
        except (ValueError, TypeError):
            continue
    avg_trade_size = statistics.mean(sizes) if sizes else 0

    # Time range
    times = [f["time"] for f in fills]
    first_seen = datetime.fromtimestamp(min(times) / 1000, tz=timezone.utc).isoformat()
    last_seen = datetime.fromtimestamp(max(times) / 1000, tz=timezone.utc).isoformat()

    # Sample trades (last 5)
    sorted_fills = sorted(fills, key=lambda f: f["time"], reverse=True)
    sample_trades = [
        {
            "time": f["time"],
            "side": f.get("side", ""),
            "px": f.get("px", ""),
            "sz": f.get("sz", ""),
            "closedPnl": f.get("closedPnl", "0"),
        }
        for f in sorted_fills[:5]
    ]

    return {
        "bot_score": round(bot_score, 1),
        "total_trades": len(fills),
        "trades_per_day": round(trades_per_day, 1),
        "win_rate": round(win_rate, 3),
        "total_pnl": round(total_pnl, 2),
        "avg_trade_size": round(avg_trade_size, 4),
        "pattern_type": pattern_type,
        "avg_interval_min": round(avg_interval, 1),
        "size_consistency": round(size_consistency, 3),
        "first_seen": first_seen,
        "last_seen": last_seen,
        "sample_trades": sample_trades,
    }
