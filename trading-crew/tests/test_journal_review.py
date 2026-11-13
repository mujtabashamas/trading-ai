"""Tests for tools/journal-review.py against the sample journal (numbers worked out by hand)."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("journal_review", ROOT / "tools" / "journal-review.py")
jr = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(jr)

HEADER = "date_utc,time_utc,side,entry,stop,target,lots,planned_risk_usd,result_usd,exit_reason,setup,alert_id,warden_verdict,followed_plan,notes\n"


class JournalReview(unittest.TestCase):
    def setUp(self):
        self.r = jr.review(jr.read_rows(ROOT / "workspace" / "sample-journal.csv"))

    def test_totals(self):
        self.assertEqual((self.r["n"], self.r["wins"], self.r["losses"]), (12, 6, 6))
        self.assertEqual(self.r["net"], 76.0)
        self.assertEqual(self.r["win_rate"], 50.0)

    def test_average_win_loss_and_breakeven(self):
        self.assertEqual(self.r["avg_win"], 31.0)
        self.assertEqual(self.r["avg_loss"], -18.33)
        self.assertEqual(self.r["breakeven_win_rate"], 37.2)

    def test_after_loss_and_after_win(self):
        self.assertEqual((self.r["after_loss"]["n"], self.r["after_loss"]["net"]), (6, 36.0))
        self.assertEqual((self.r["after_win"]["n"], self.r["after_win"]["net"]), (5, 8.0))

    def test_by_lot_and_by_day(self):
        self.assertEqual(self.r["by_lot"]["0.03"], {"n": 1, "net": -24.0})
        self.assertEqual(self.r["by_day"]["2026-11-03"], {"n": 3, "net": -2.0})

    def test_loss_bigger_than_planned_is_counted(self):
        self.assertEqual(self.r["losses_bigger_than_planned"], {"n": 1, "of_losses_with_a_plan": 6})

    def test_open_trades_and_bad_rows_are_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "j.csv"
            p.write_text(HEADER + "2026-11-13,09:00,Sell,0,0,0,0.02,20,,,,,,,\n2026-11-13,10:00,Sell,0,0,0,0.02,20,abc,,,,,,\n2026-11-13,11:00,Sell,0,0,0,0.02,20,15,,,,,,\n")
            self.assertEqual(jr.review(jr.read_rows(p))["n"], 1)

    def test_empty_journal(self):
        self.assertEqual(jr.review([]), {"n": 0})
        self.assertEqual(jr.read_rows("/nonexistent/j.csv"), [])

    def test_help_prints_usage_and_a_missing_file_is_an_error(self):
        import io, contextlib, sys
        out = io.StringIO()
        old = sys.argv
        try:
            sys.argv = ["journal-review.py", "--help"]
            with contextlib.redirect_stdout(out):
                jr.main()
            self.assertIn("Usage", out.getvalue())
            sys.argv = ["journal-review.py", "/nonexistent/journal.csv"]
            with self.assertRaises(SystemExit) as cm:
                jr.main()
            self.assertIn("Cannot find", str(cm.exception))
        finally:
            sys.argv = old


if __name__ == "__main__":
    unittest.main()
