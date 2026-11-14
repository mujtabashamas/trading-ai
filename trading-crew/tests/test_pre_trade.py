"""Tests for tools/pre-trade.py."""
import importlib.util
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("pre_trade", ROOT / "tools" / "pre-trade.py")
pt = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pt)
rc = pt.rc

HEADER = "date_utc,time_utc,side,entry,stop,target,lots,planned_risk_usd,result_usd,exit_reason,setup,alert_id,warden_verdict,followed_plan,notes\n"
NOW = datetime(2026, 11, 13, 12, 0, tzinfo=timezone.utc)


def run(args, rows=()):
    """rows: list of (time_utc, result) on 2026-11-13."""
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "j.csv"
        path.write_text(HEADER + "".join(f"2026-11-13,{t},Sell,0,0,0,0.02,16,{r},,,,,,\n" for t, r in rows))
        known, limits = pt.parse(args + ["--journal", str(path)])
        return pt.gate(known, limits, rc.read_trades(path, limits.tz_offset), NOW)


class PreTrade(unittest.TestCase):
    def test_clean_sell_numbers(self):
        out = run(["--side", "sell", "--entry", "3912", "--stop", "3921", "--target", "3892"])
        self.assertEqual(out["stop_points"], 9.0)
        self.assertEqual(out["target_points"], 20.0)
        self.assertEqual(out["reward_to_risk"], 2.22)
        self.assertEqual(out["lot"], 0.02)          # 20 / (9 x 100) = 0.0222 -> 0.02
        self.assertEqual(out["risk_usd_at_lot"], 18.0)
        self.assertEqual(out["verdict"], "GO")

    def test_buy_geometry(self):
        out = run(["--side", "buy", "--entry", "3900", "--stop", "3892", "--target", "3920"])
        self.assertEqual((out["stop_points"], out["reward_to_risk"], out["lot"]), (8.0, 2.5, 0.02))

    def test_stop_on_the_wrong_side_is_an_error(self):
        with self.assertRaises(ValueError):
            run(["--side", "sell", "--entry", "3912", "--stop", "3900"])
        with self.assertRaises(ValueError):
            run(["--side", "buy", "--entry", "3900", "--stop", "3910"])

    def test_target_on_the_wrong_side_is_an_error(self):
        with self.assertRaises(ValueError):
            run(["--side", "sell", "--entry", "3912", "--stop", "3921", "--target", "3930"])

    def test_stopped_day_makes_the_verdict_stop(self):
        out = run(["--side", "sell", "--entry", "3912", "--stop", "3921"], rows=[("08:00", -16), ("09:00", -17)])
        self.assertEqual(out["verdict"], "STOP")
        self.assertEqual(out["day_state"], "STOP")
        self.assertTrue(any("already stopped" in r for r in out["reasons"]))

    def test_stop_too_wide_for_the_smallest_lot(self):
        out = run(["--side", "sell", "--entry", "3912", "--stop", "3952"])  # 40 points: 0.005 lot < 0.01
        self.assertEqual(out["lot"], 0.0)
        self.assertEqual(out["verdict"], "STOP")

    def test_remaining_loss_budget_shrinks_the_lot(self):
        out = run(["--side", "sell", "--entry", "3912", "--stop", "3920"], rows=[("06:00", -90)])  # $10 budget left, 8 points
        self.assertEqual(out["risk_usd_allowed"], 10.0)
        self.assertEqual(out["lot"], 0.01)

    def test_min_rr_flag(self):
        out = run(["--side", "sell", "--entry", "3912", "--stop", "3921", "--target", "3905", "--min-rr", "1.5"])  # 7 / 9 = 0.78
        self.assertEqual(out["verdict"], "CAUTION")
        self.assertTrue(any("below your minimum" in r for r in out["reasons"]))

    def test_min_rr_without_a_target_is_a_caution(self):
        out = run(["--side", "sell", "--entry", "3912", "--stop", "3921", "--min-rr", "1.5"])
        self.assertEqual(out["verdict"], "CAUTION")

    def test_min_rr_off_by_default(self):
        out = run(["--side", "sell", "--entry", "3912", "--stop", "3921", "--target", "3910"])
        self.assertEqual(out["verdict"], "GO")

    def test_lot_cap_is_a_caution(self):
        out = run(["--side", "sell", "--entry", "3912", "--stop", "3913", "--risk-per-trade", "1000"])
        self.assertEqual(out["lot"], 0.10)
        self.assertEqual(out["verdict"], "CAUTION")

    def test_bad_limit_values_are_rejected_like_risk_check(self):
        import contextlib, io
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            pt.parse(["--side", "buy", "--entry", "3900", "--stop", "3892", "--stop-loss", "-5"])


if __name__ == "__main__":
    unittest.main()
