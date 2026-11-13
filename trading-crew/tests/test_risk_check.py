"""Tests for tools/risk-check.py. Run: python3 -I -m unittest discover -s trading-crew/tests"""
import importlib.util
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("risk_check", Path(__file__).resolve().parents[1] / "tools" / "risk-check.py")
rc = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(rc)

HEADER = "date_utc,time_utc,side,entry,stop,target,lots,planned_risk_usd,result_usd,exit_reason,setup,alert_id,warden_verdict,followed_plan,notes\n"
NOW = datetime(2026, 11, 13, 12, 0, tzinfo=timezone.utc)


def run(rows, *extra, now="2026-11-13T12:00:00"):
    """rows: list of (time_utc, result) on 2026-11-13; result None = open."""
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "j.csv"
        body = "".join(f"2026-11-13,{t},Sell,0,0,0,0.02,20,{'' if r is None else r},,,,,,\n" for t, r in rows)
        path.write_text(HEADER + body)
        a = rc.parse_args(["--journal", str(path), "--now", now, *extra])
        return rc.assess(rc.read_trades(path, a.tz_offset), datetime.fromisoformat(now).replace(tzinfo=timezone.utc), a)


class RiskCheck(unittest.TestCase):
    def test_no_journal_is_go(self):
        a = rc.parse_args(["--journal", "/nonexistent/j.csv", "--now", "2026-11-13T12:00:00"])
        out = rc.assess(rc.read_trades(a.journal, 0), NOW, a)
        self.assertEqual(out["state"], "GO")
        self.assertEqual(out["trades_left"], 5)

    def test_day_loss_limit_stops(self):
        out = run([("08:00", -60), ("09:00", -45)])
        self.assertEqual(out["state"], "STOP")
        self.assertEqual(out["pnl_today"], -105)
        self.assertTrue(any("loss limit" in r.lower() for r in out["reasons"]))

    def test_profit_target_stops(self):
        out = run([("08:00", 120), ("09:00", 90)])
        self.assertEqual(out["state"], "STOP")
        self.assertTrue(any("profit target" in r.lower() for r in out["reasons"]))

    def test_trade_limit_stops(self):
        out = run([("06:00", 5), ("07:00", 5), ("08:00", 5), ("09:00", 5), ("10:00", 5)])
        self.assertEqual(out["state"], "STOP")
        self.assertEqual(out["trades_left"], 0)

    def test_two_losses_in_a_row_stops_even_if_small(self):
        out = run([("08:00", -10), ("09:00", -10)])
        self.assertEqual(out["state"], "STOP")
        self.assertEqual(out["consecutive_losses"], 2)

    def test_win_between_losses_resets_streak(self):
        out = run([("08:00", -10), ("09:00", 15), ("10:00", -10)], now="2026-11-13T12:00:00")
        self.assertEqual(out["consecutive_losses"], 1)
        self.assertEqual(out["state"], "CAUTION")  # one loss in a row, one more stops the day

    def test_cooldown_after_a_loss(self):
        out = run([("11:55", -10)], now="2026-11-13T12:00:00")
        self.assertEqual(out["state"], "CAUTION")
        self.assertIsNotNone(out["cooldown_until_utc"])
        self.assertTrue(any("cool-down" in r.lower() for r in out["reasons"]))

    def test_cooldown_over(self):
        out = run([("11:30", -10)], now="2026-11-13T12:00:00")
        self.assertIsNone(out["cooldown_until_utc"])

    def test_cooldown_only_after_latest_trade_is_a_loss(self):
        out = run([("11:50", -10), ("11:58", 12)], now="2026-11-13T12:00:00")
        self.assertIsNone(out["cooldown_until_utc"])

    def test_loss_budget_caution(self):
        out = run([("06:00", -70)], now="2026-11-13T12:00:00")
        self.assertEqual(out["state"], "CAUTION")
        self.assertEqual(out["loss_budget_left"], 30)

    def test_open_trade_is_flagged_not_counted_as_result(self):
        out = run([("11:00", None)])
        self.assertEqual(out["open_trades"], 1)
        self.assertEqual(out["pnl_today"], 0)
        self.assertEqual(out["state"], "CAUTION")

    def test_other_days_are_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "j.csv"
            path.write_text(HEADER + "2026-11-12,09:00,Sell,0,0,0,0.02,20,-500,,,,,,\n")
            a = rc.parse_args(["--journal", str(path), "--now", "2026-11-13T12:00:00"])
            out = rc.assess(rc.read_trades(path, 0), NOW, a)
            self.assertEqual(out["state"], "GO")
            self.assertEqual(out["trades_today"], 0)

    def test_timezone_offset_moves_the_day_boundary(self):
        # 22:00 UTC on the 13th is 03:00 on the 14th in UTC+5, so the 13th trade is "yesterday".
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "j.csv"
            path.write_text(HEADER + "2026-11-13,22:00,Sell,0,0,0,0.02,20,-50,,,,,,\n")
            now = datetime(2026, 11, 13, 23, 0, tzinfo=timezone.utc)
            a = rc.parse_args(["--journal", str(path), "--tz-offset", "5"])
            self.assertEqual(rc.assess(rc.read_trades(path, 5), now, a)["trades_today"], 1)
            now2 = datetime(2026, 11, 13, 23, 30, tzinfo=timezone.utc)  # same local day (04:30 on the 14th) as 03:00
            self.assertEqual(rc.assess(rc.read_trades(path, 5), now2, a)["trades_today"], 1)
            now3 = datetime(2026, 11, 14, 5, 0, tzinfo=timezone.utc)  # 10:00 local on the 14th: still the 14th
            self.assertEqual(rc.assess(rc.read_trades(path, 5), now3, a)["trades_today"], 1)
            now4 = datetime(2026, 11, 14, 20, 0, tzinfo=timezone.utc)  # 01:00 on the 15th local: new day
            self.assertEqual(rc.assess(rc.read_trades(path, 5), now4, a)["trades_today"], 0)

    def test_lot_sizing_matches_the_playbook_example(self):
        # $20 risk, 8 point stop, $100 per point per lot -> 0.025 -> rounds down to 0.02
        out = run([], "--stop-points", "8")
        self.assertEqual(out["sizing"]["lot"], 0.02)
        self.assertEqual(out["sizing"]["risk_usd_at_lot"], 16.0)

    def test_lot_sizing_uses_remaining_loss_budget(self):
        out = run([("06:00", -90)], "--stop-points", "8")  # only $10 of the day budget is left
        self.assertEqual(out["sizing"]["risk_usd_allowed"], 10.0)
        self.assertEqual(out["sizing"]["lot"], 0.01)

    def test_lot_sizing_skips_when_stop_too_wide(self):
        out = run([], "--stop-points", "40")  # $20 / (40 x 100) = 0.005 lot, below the 0.01 minimum
        self.assertEqual(out["sizing"]["lot"], 0.0)
        self.assertIn("skip", out["sizing"]["verdict"])

    def test_lot_cap(self):
        out = run([], "--stop-points", "1", "--risk-per-trade", "1000")
        self.assertEqual(out["sizing"]["lot"], 0.10)
        self.assertTrue(out["sizing"]["capped_by_max_lot"])

    def test_future_dated_row_is_flagged_not_ignored(self):
        out = run([("13:00", -5)], now="2026-11-13T12:00:00")  # row is an hour after "now"
        self.assertEqual(out["trades_today"], 1)
        self.assertEqual(out["state"], "CAUTION")
        self.assertTrue(any("dated after now" in r for r in out["reasons"]))

    def test_sample_journal_two_losses_stop_the_day(self):
        sample = Path(__file__).resolve().parents[1] / "workspace" / "sample-journal.csv"
        a = rc.parse_args(["--journal", str(sample), "--now", "2026-11-03T12:00:00"])
        out = rc.assess(rc.read_trades(sample, 0), datetime(2026, 11, 3, 12, 0, tzinfo=timezone.utc), a)
        self.assertEqual(out["consecutive_losses"], 2)
        self.assertEqual(out["state"], "STOP")

    def test_negative_or_zero_limits_are_rejected_with_a_clear_message(self):
        import io, contextlib
        for bad in (["--stop-loss", "-60"], ["--stop-win", "0"], ["--stop-points", "0"], ["--max-lot", "-1"], ["--stop-loss", "abc"]):
            err = io.StringIO()
            with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
                rc.parse_args(bad)
            self.assertIn("must be", err.getvalue(), bad)

    def test_a_positive_loss_limit_is_accepted(self):
        self.assertEqual(rc.parse_args(["--stop-loss", "60"]).stop_loss, 60.0)

    def test_clock_override_is_marked_and_never_reports_plain_go(self):
        import io, contextlib, json, sys
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "j.csv"
            path.write_text(HEADER)
            old = sys.argv
            buf = io.StringIO()
            try:
                with contextlib.redirect_stdout(buf):
                    rc.main(["--journal", str(path), "--now", "2026-11-14T09:00:00"])
            finally:
                sys.argv = old
            out = json.loads(buf.getvalue())
            self.assertTrue(out["clock_overridden"])
            self.assertEqual(out["state"], "CAUTION")
            self.assertIn("NOT the real day", out["reasons"][0])

    def test_real_clock_run_is_not_marked(self):
        import io, contextlib, json
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "j.csv"
            path.write_text(HEADER)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc.main(["--journal", str(path)])
            self.assertNotIn("clock_overridden", json.loads(buf.getvalue()))


if __name__ == "__main__":
    unittest.main()
