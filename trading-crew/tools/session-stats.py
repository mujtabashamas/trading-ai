#!/usr/bin/env python3
"""Average candle range and move by hour of day.

Usage: python3 -I trading-crew/tools/session-stats.py candles.json [utc_offset_hours]

Input: a JSON list of candles {time (unix seconds), open, high, low, close, volume}.
Prints, for each UTC hour: number of candles, average high-low range, average absolute
open-to-close move, and the local hour for the given offset (default 5 = Pakistan time).
Descriptive only: it says when gold moved, not what it will do next.
"""
import json
import sys
from collections import defaultdict
from datetime import datetime, timezone


def hourly_stats(candles):
    """Return {utc_hour: (count, avg_range, avg_abs_move)}."""
    buckets = defaultdict(lambda: [0, 0.0, 0.0])
    for c in candles:
        hour = datetime.fromtimestamp(c["time"], tz=timezone.utc).hour
        b = buckets[hour]
        b[0] += 1
        b[1] += c["high"] - c["low"]
        b[2] += abs(c["close"] - c["open"])
    return {h: (n, r / n, m / n) for h, (n, r, m) in buckets.items()}


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    candles = json.load(open(sys.argv[1]))
    offset = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    stats = hourly_stats(candles)
    days = len({datetime.fromtimestamp(c["time"], tz=timezone.utc).date() for c in candles})
    print(f"{len(candles)} candles over {days} days")
    print("utc  local  candles  avg_range  avg_move")
    for h in sorted(stats):
        n, rng, mv = stats[h]
        print(f"{h:02d}   {(h + offset) % 24:02d}     {n:5d}    {rng:8.2f}  {mv:8.2f}")
    if days < 10:
        print(f"\nNote: only {days} days of data. Hour-by-hour averages from a few days are a pointer, not a finding.")


if __name__ == "__main__":
    main()
