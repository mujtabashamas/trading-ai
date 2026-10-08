#!/usr/bin/env python3
"""Signal Accuracy Scorer — reads bot logs, fetches follow-up price data, scores each signal."""

import argparse
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from binance_data.data_fetcher import fetch_klines
from adaptive_strategy.config import TIMEFRAMES


def parse_args(argv=None):
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        description="Score signal accuracy from bot logs")
    parser.add_argument("--log-dir", default="logs",
                        help="Directory with bot log files (default: logs/)")
    parser.add_argument("--output", default="results",
                        help="Output directory for reports (default: results/)")
    parser.add_argument("--lookahead", type=int, default=10,
                        help="Candles to look ahead for scoring (default: 10)")
    parser.add_argument("--coins", nargs="*", default=None,
                        help="Filter to specific coins (default: all found)")
    return parser.parse_args(argv)


def parse_log_entry(line):
    """Parse a single pipe-delimited log line into a dict.

    Expected format (from bot.py format_log_entry):
        2026-02-08 14:00:00 coin=BTC | tf=1h | signal=LONG | strength=50 | regime=TRENDING | adx=28.5 | close=42000.5 | stop_loss=41500.0 | reason=EMA cross | rsi=45.0

    Returns:
        dict with keys: timestamp, coin, tf, signal, strength, regime, adx, close, stop_loss, reason
        or None if the line cannot be parsed.
    """
    line = line.strip()
    if not line:
        return None

    # Extract timestamp prefix: "YYYY-MM-DD HH:MM:SS" then the rest
    ts_match = re.match(r"(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\s+(.+)", line)
    if not ts_match:
        return None

    timestamp_str = ts_match.group(1)
    rest = ts_match.group(2)

    try:
        timestamp = datetime.strptime(timestamp_str, "%Y-%m-%d %H:%M:%S").replace(
            tzinfo=timezone.utc)
    except ValueError:
        return None

    # Split by pipe and parse key=value pairs
    fields = {}
    for part in rest.split("|"):
        part = part.strip()
        eq_idx = part.find("=")
        if eq_idx > 0:
            key = part[:eq_idx].strip()
            value = part[eq_idx + 1:].strip()
            fields[key] = value

    # Validate required fields
    required = {"coin", "tf", "signal", "strength", "close"}
    if not required.issubset(fields.keys()):
        return None

    signal = fields["signal"]
    if signal not in ("LONG", "SHORT", "NEUTRAL"):
        return None

    try:
        strength = int(fields["strength"])
        close = float(fields["close"])
    except (ValueError, TypeError):
        return None

    adx_val = fields.get("adx", "N/A")
    try:
        adx = float(adx_val)
    except (ValueError, TypeError):
        adx = None

    return {
        "timestamp": timestamp,
        "coin": fields["coin"],
        "tf": fields["tf"],
        "signal": signal,
        "strength": strength,
        "regime": fields.get("regime", "UNKNOWN"),
        "adx": adx,
        "close": close,
        "stop_loss": fields.get("stop_loss"),
        "reason": fields.get("reason", ""),
    }


def parse_log_file(filepath):
    """Parse all entries from a bot log file.

    Args:
        filepath: Path to a log file.

    Returns:
        List of parsed signal dicts (NEUTRAL signals are skipped).
    """
    entries = []
    with open(filepath, "r") as f:
        for line in f:
            entry = parse_log_entry(line)
            if entry is not None and entry["signal"] != "NEUTRAL":
                entries.append(entry)
    return entries


def score_signal(coin, tf, signal_time, signal_close, signal_direction,
                 lookahead, fetch_fn=None):
    """Score a single signal by looking at subsequent price action.

    Args:
        coin: Coin symbol (e.g. "BTC").
        tf: Timeframe (e.g. "1h").
        signal_time: datetime of the signal candle.
        signal_close: Close price at signal time.
        signal_direction: "LONG" or "SHORT".
        lookahead: Number of candles to look ahead.
        fetch_fn: Callable to fetch klines (default: fetch_klines).

    Returns:
        dict with: hit, change_pct, mfe_pct, mae_pct, close_after
        or None if insufficient data.
    """
    if fetch_fn is None:
        fetch_fn = fetch_klines

    # Fetch enough candles to cover signal time + lookahead
    df = fetch_fn(coin, tf, limit=200)

    if df.empty:
        return None

    # Find the candle at or closest after signal_time
    # Align tz-awareness: match signal_time to the DataFrame's open_time dtype
    cmp_time = signal_time
    if hasattr(df["open_time"].dtype, "tz"):
        # open_time is tz-aware
        if signal_time.tzinfo is None:
            import pytz
            cmp_time = signal_time.replace(tzinfo=timezone.utc)
    else:
        # open_time is tz-naive
        if signal_time.tzinfo is not None:
            cmp_time = signal_time.replace(tzinfo=None)
    mask = df["open_time"] >= cmp_time
    if not mask.any():
        return None

    signal_idx = mask.idxmax()

    # Need at least `lookahead` candles after the signal
    end_idx = signal_idx + lookahead
    if end_idx >= len(df):
        return None

    # Get the lookahead window
    window = df.iloc[signal_idx + 1:end_idx + 1]
    if window.empty:
        return None

    close_after = df.iloc[end_idx]["close"]
    change_pct = (close_after - signal_close) / signal_close * 100

    # MFE and MAE within lookahead window
    highs = window["high"]
    lows = window["low"]

    if signal_direction == "LONG":
        mfe_pct = (highs.max() - signal_close) / signal_close * 100
        mae_pct = (lows.min() - signal_close) / signal_close * 100
        hit = bool(change_pct > 0)
    else:  # SHORT
        mfe_pct = (signal_close - lows.min()) / signal_close * 100
        mae_pct = (signal_close - highs.max()) / signal_close * 100
        hit = bool(change_pct < 0)

    return {
        "hit": hit,
        "change_pct": round(float(change_pct), 4),
        "mfe_pct": round(float(mfe_pct), 4),
        "mae_pct": round(float(mae_pct), 4),
        "close_after": close_after,
    }


def _strength_bucket(strength):
    """Categorize signal strength into a bucket label."""
    if strength <= 30:
        return "1-30 (weak)"
    elif strength <= 60:
        return "31-60 (moderate)"
    else:
        return "61-100 (strong)"


def generate_report(scored_signals):
    """Build a plain-text accuracy report from scored signals.

    Args:
        scored_signals: List of dicts, each containing the original signal fields
                       plus scoring results (hit, change_pct, mfe_pct, mae_pct).

    Returns:
        Report string.
    """
    if not scored_signals:
        return "No signals to report."

    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    total = len(scored_signals)
    hits = sum(1 for s in scored_signals if s["hit"])
    accuracy = hits / total * 100

    lines = [
        f"=== Signal Accuracy Report — {date_str} ===",
        f"Total signals scored: {total}",
        f"Overall accuracy: {accuracy:.1f}% ({hits}/{total})",
        "",
        "By direction:",
    ]

    # By direction
    for direction in ("LONG", "SHORT"):
        group = [s for s in scored_signals if s["signal"] == direction]
        if not group:
            continue
        g_hits = sum(1 for s in group if s["hit"])
        g_total = len(group)
        g_acc = g_hits / g_total * 100

        gains = [s["change_pct"] for s in group if s["hit"]]
        losses = [s["change_pct"] for s in group if not s["hit"]]

        avg_gain = sum(gains) / len(gains) if gains else 0.0
        avg_loss = sum(losses) / len(losses) if losses else 0.0

        # For SHORT: gain is negative change_pct (price went down = profit)
        if direction == "SHORT":
            avg_gain = -avg_gain if gains else 0.0
            avg_loss = -avg_loss if losses else 0.0

        lines.append(
            f"  {direction}:  {g_acc:.1f}% ({g_hits}/{g_total})"
            f"  avg_gain=+{abs(avg_gain):.1f}%  avg_loss=-{abs(avg_loss):.1f}%"
        )

    # By regime
    lines.append("")
    lines.append("By regime:")
    regimes = sorted(set(s["regime"] for s in scored_signals))
    for regime in regimes:
        group = [s for s in scored_signals if s["regime"] == regime]
        g_hits = sum(1 for s in group if s["hit"])
        g_total = len(group)
        g_acc = g_hits / g_total * 100
        lines.append(f"  {regime}: {g_acc:.1f}% ({g_hits}/{g_total})")

    # By timeframe
    lines.append("")
    lines.append("By timeframe:")
    tfs = sorted(set(s["tf"] for s in scored_signals),
                 key=lambda t: TIMEFRAMES.index(t) if t in TIMEFRAMES else 99)
    for tf in tfs:
        group = [s for s in scored_signals if s["tf"] == tf]
        g_hits = sum(1 for s in group if s["hit"])
        g_total = len(group)
        g_acc = g_hits / g_total * 100
        lines.append(f"  {tf}:  {g_acc:.1f}%")

    # By strength bucket
    lines.append("")
    lines.append("By strength bucket:")
    for bucket_label in ("1-30 (weak)", "31-60 (moderate)", "61-100 (strong)"):
        group = [s for s in scored_signals if _strength_bucket(s["strength"]) == bucket_label]
        if not group:
            continue
        g_hits = sum(1 for s in group if s["hit"])
        g_total = len(group)
        g_acc = g_hits / g_total * 100
        lines.append(f"  {bucket_label}: {g_acc:.1f}%")

    # Top performers
    sorted_by_change = sorted(scored_signals,
                              key=lambda s: abs(s["change_pct"]) if s["hit"] else 0,
                              reverse=True)
    top = [s for s in sorted_by_change if s["hit"]][:5]
    if top:
        lines.append("")
        lines.append("Top performers:")
        for s in top:
            sign = "+" if s["change_pct"] > 0 else ""
            lines.append(
                f"  {s['coin']} {s['tf']} {s['signal']}  str={s['strength']}"
                f" → {sign}{s['change_pct']:.1f}%"
            )

    # Worst signals
    worst = sorted([s for s in scored_signals if not s["hit"]],
                   key=lambda s: abs(s["change_pct"]), reverse=True)[:5]
    if worst:
        lines.append("")
        lines.append("Worst:")
        for s in worst:
            sign = "+" if s["change_pct"] > 0 else ""
            lines.append(
                f"  {s['coin']} {s['tf']} {s['signal']}  str={s['strength']}"
                f" → {sign}{s['change_pct']:.1f}%"
            )

    return "\n".join(lines)


def generate_detail_lines(scored_signals):
    """Generate per-signal detail lines for a coin.

    Returns:
        List of formatted strings (header + data rows).
    """
    header = (
        f"{'time':<21}| {'tf':<4}| {'signal':<7}| {'str':<4}| "
        f"{'close':>9}| {'after':>9}| {'change%':>8}| "
        f"{'MFE%':>6}| {'MAE%':>6}| hit"
    )
    lines = [header, "-" * len(header)]

    for s in scored_signals:
        ts = s["timestamp"].strftime("%Y-%m-%d %H:%M UTC")
        hit_str = "YES" if s["hit"] else "NO"
        sign = "+" if s["change_pct"] >= 0 else ""
        mfe_sign = "+" if s["mfe_pct"] >= 0 else ""
        mae_sign = "+" if s["mae_pct"] >= 0 else ""

        lines.append(
            f"{ts:<21}| {s['tf']:<4}| {s['signal']:<7}| {s['strength']:<4}| "
            f"{s['close']:>9.1f}| {s['close_after']:>9.1f}| "
            f"{sign}{s['change_pct']:>6.2f}%| "
            f"{mfe_sign}{s['mfe_pct']:>4.1f}%| "
            f"{mae_sign}{s['mae_pct']:>4.1f}%| {hit_str}"
        )

    return lines


def main(argv=None):
    args = parse_args(argv)
    log_dir = args.log_dir
    output_dir = args.output
    lookahead = args.lookahead
    coin_filter = [c.upper() for c in args.coins] if args.coins else None

    if not os.path.isdir(log_dir):
        print(f"Log directory not found: {log_dir}")
        return

    os.makedirs(output_dir, exist_ok=True)

    # Collect all log files
    log_files = sorted(Path(log_dir).glob("*.log"))
    if not log_files:
        print(f"No log files found in {log_dir}")
        return

    # Parse all entries
    all_entries = []
    for lf in log_files:
        entries = parse_log_file(str(lf))
        all_entries.extend(entries)

    if coin_filter:
        all_entries = [e for e in all_entries if e["coin"] in coin_filter]

    if not all_entries:
        print("No scorable signals found in logs.")
        return

    print(f"Found {len(all_entries)} signals to score (lookahead={lookahead})...")

    # Score each signal (with rate-limit handling)
    scored = []
    for i, entry in enumerate(all_entries):
        for attempt in range(3):
            try:
                result = score_signal(
                    coin=entry["coin"],
                    tf=entry["tf"],
                    signal_time=entry["timestamp"],
                    signal_close=entry["close"],
                    signal_direction=entry["signal"],
                    lookahead=lookahead,
                )
                break
            except Exception as e:
                if "429" in str(e) and attempt < 2:
                    time.sleep(2 * (attempt + 1))
                    continue
                result = None
                break
        if result is None:
            print(f"  Skip (no data): {entry['coin']} {entry['tf']} "
                  f"{entry['timestamp'].strftime('%Y-%m-%d %H:%M')}")
            continue

        scored_entry = {**entry, **result}
        scored.append(scored_entry)

        # Brief pause every 10 requests to avoid rate limits
        if (i + 1) % 10 == 0:
            time.sleep(0.5)

    if not scored:
        print("No signals could be scored (insufficient price data).")
        return

    print(f"Scored {len(scored)} / {len(all_entries)} signals.\n")

    # Generate summary report
    report = generate_report(scored)
    print(report)

    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    report_path = os.path.join(output_dir, f"accuracy_{date_str}.txt")
    with open(report_path, "w") as f:
        f.write(report + "\n")
    print(f"\nReport saved: {report_path}")

    # Generate per-coin detail files
    coins_in_data = sorted(set(s["coin"] for s in scored))
    for coin in coins_in_data:
        coin_signals = [s for s in scored if s["coin"] == coin]
        detail_lines = generate_detail_lines(coin_signals)
        detail_path = os.path.join(output_dir, f"signals_{coin}_{date_str}.txt")
        with open(detail_path, "w") as f:
            f.write("\n".join(detail_lines) + "\n")
        print(f"Detail saved: {detail_path}")


if __name__ == "__main__":
    main()
