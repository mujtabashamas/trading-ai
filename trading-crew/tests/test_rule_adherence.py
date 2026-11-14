"""Tests for tools/rule-adherence.py. Sample-journal numbers were worked out by hand."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("rule_adherence", ROOT / "tools" / "rule-adherence.py")
ra = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ra)

HEADER = "date_utc,time_utc,side,entry,stop,target,lots,planned_risk_usd,result_usd,exit_reason,setup,alert_id,warden_verdict,followed_plan,notes\n"


def run(rows, *flags):
    """rows: (date, time, lots, planned, result)."""
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "j.csv"
        path.write_text(HEADER + "".join(f"{dt},{tm},Sell,0,0,0,{lots},{pl},{res},,,,,,\n" for dt, tm, lots, pl, res in rows))
        a = ra.parse_args([str(path), *flags])
        return ra.evaluate(ra.read_rows(path), a)


class RuleAdherence(unittest.TestCase):
    def test_sample_journal(self):
        sample = ROOT / "workspace" / "sample-journal.csv"
        flags, s = ra.evaluate(ra.read_rows(sample), ra.parse_args([str(sample)]))
        self.assertEqual((s["trades"], s["clean"], s["flagged"]), (12, 9, 3))
        self.assertEqual(s["adherence_pct"], 75.0)
        self.assertEqual((s["net_clean"], s["net_flagged"]), (88.0, -12.0))
        self.assertEqual(s["by_rule"], {"loss bigger than planned": 1, "planned risk above limit": 1, "taken after the losses-in-a-row stop": 1})

    def test_lot_above_cap(self):
        _, s = run([("2026-11-02", "08:00", 0.2, 16, 10)])
        self.assertEqual(s["by_rule"], {"lot above cap": 1})

    def test_sixth_trade_of_the_day_is_flagged(self):
        rows = [("2026-11-02", f"0{h}:00", 0.02, 16, 5) for h in range(1, 7)]
        flags, s = run(rows)
        self.assertEqual(s["flagged"], 1)
        self.assertEqual(s["by_rule"], {"beyond trades-a-day limit": 1})

    def test_cooldown_after_a_loss(self):
        _, s = run([("2026-11-02", "08:00", 0.02, 16, -16), ("2026-11-02", "08:05", 0.02, 16, 10)])
        self.assertEqual(s["by_rule"], {"inside the cool-down after a loss": 1})

    def test_no_cooldown_flag_after_a_win(self):
        _, s = run([("2026-11-02", "08:00", 0.02, 16, 10), ("2026-11-02", "08:05", 0.02, 16, 10)])
        self.assertEqual(s["flagged"], 0)

    def test_trade_after_the_day_loss_limit(self):
        # losses sized to their own plan (60 planned, 55 and 60 lost), risk limit raised so only the day-loss rule can trip
        rows = [("2026-11-02", "06:00", 0.02, 60, -55), ("2026-11-02", "08:00", 0.02, 60, 10),
                ("2026-11-02", "10:00", 0.02, 60, -60), ("2026-11-02", "12:00", 0.02, 60, 5)]
        flags, s = run(rows, "--max-consecutive", "9", "--risk-per-trade", "100")
        self.assertEqual(s["by_rule"], {"taken after the day loss limit": 1})  # day at -105 before the 4th trade

    def test_trade_after_the_profit_target(self):
        _, s = run([("2026-11-02", "06:00", 0.02, 20, 120), ("2026-11-02", "08:00", 0.02, 20, 90), ("2026-11-02", "10:00", 0.02, 20, 5)])
        self.assertEqual(s["by_rule"], {"taken after the day profit target": 1})

    def test_days_are_scored_separately(self):
        _, s = run([("2026-11-02", "08:00", 0.02, 16, -16), ("2026-11-02", "10:00", 0.02, 16, -16), ("2026-11-03", "08:00", 0.02, 16, 10)])
        self.assertEqual(s["flagged"], 0)  # the new day starts with a clean streak

    def test_timezone_offset_moves_the_day_boundary(self):
        rows = [("2026-11-02", "17:00", 0.02, 16, -16), ("2026-11-02", "19:30", 0.02, 16, -16), ("2026-11-02", "21:00", 0.02, 16, 5)]
        _, s0 = run(rows)                         # one UTC day: third trade follows two losses
        _, s5 = run(rows, "--tz-offset", "5")     # 19:30 UTC is already the next local day: streak resets
        self.assertEqual(s0["flagged"], 1)
        self.assertEqual(s5["flagged"], 0)

    def test_missing_file_and_empty_journal(self):
        import contextlib, io
        with self.assertRaises(SystemExit):
            ra.main(["/nonexistent/j.csv"])
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "j.csv"
            p.write_text(HEADER)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                ra.main([str(p)])
            self.assertIn("No closed trades", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
