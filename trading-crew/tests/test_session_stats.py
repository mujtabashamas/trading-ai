"""Tests for tools/session-stats.py."""
import importlib.util
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("session_stats", Path(__file__).resolve().parents[1] / "tools" / "session-stats.py")
ss = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ss)

BASE = 1767225600  # 2026-01-01 00:00 UTC


def candle(i, high, low, close):
    return {"time": BASE + i * 900, "open": 100, "high": high, "low": low, "close": close, "volume": 1}


class SessionStats(unittest.TestCase):
    def test_average_range_and_move_by_hour(self):
        cs = [candle(i, 103, 100, 102) for i in range(4)] + [candle(i, 101, 100, 100.5) for i in range(4, 8)]
        st = ss.hourly_stats(cs)
        self.assertEqual(st[0], (4, 3.0, 2.0))
        self.assertEqual(st[1], (4, 1.0, 0.5))

    def test_empty_input(self):
        self.assertEqual(ss.hourly_stats([]), {})

    def test_candles_are_bucketed_by_utc_hour_not_local(self):
        cs = [candle(23 * 4 + 1, 110, 100, 105)]  # 23:15 UTC
        self.assertEqual(list(ss.hourly_stats(cs)), [23])


if __name__ == "__main__":
    unittest.main()
