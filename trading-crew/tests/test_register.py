"""Tests for tools/register.py and the lot gate in tools/risk-check.py. Run: python3 -I -m unittest discover -s trading-crew/tests"""
import importlib.util
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "tools"


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, TOOLS / file)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


reg = load("register", "register.py")
rc = load("risk_check_gate", "risk-check.py")


def rows(*items):
    return [{"date": d, "kind": k, "amount": a, "account": acc, "note": ""} for d, k, a, acc in items]


class Register(unittest.TestCase):
    def test_empty_register_asks_for_a_snapshot(self):
        out = reg.status([], 1000, 30, 100000)
        self.assertIsNone(out["equity_now"])
        self.assertIn("No equity snapshot", out["note"])

    def test_sweep_splits_profit_above_base(self):
        r = rows(("2026-11-01", "deposit", 1000, "main"), ("2026-11-18", "equity", 1700, "main"))
        out = reg.status(r, 1000, 30, 100000)
        self.assertEqual(out["profit_to_date"], 700)
        self.assertEqual(out["sweep_now"]["sweep"], 700)
        self.assertEqual(out["sweep_now"]["to_use"], 210)
        self.assertEqual(out["sweep_now"]["to_goal"], 490)

    def test_no_deposits_warns_that_profit_is_not_real(self):
        out = reg.status(rows(("2026-11-18", "equity", 1700, "main")), 1000, 30, 100000)
        self.assertIn("No deposits recorded", out["warning"])

    def test_sweep_rounds_down_to_ten(self):
        r = rows(("2026-11-18", "equity", 1237.4, "main"))
        self.assertEqual(reg.status(r, 1000, 30, 100000)["sweep_now"]["sweep"], 230)

    def test_under_base_sweeps_nothing(self):
        r = rows(("2026-11-18", "equity", 900, "main"))
        out = reg.status(r, 1000, 30, 100000)
        self.assertIsNone(out["sweep_now"])
        self.assertIn("under the base", out["note"])

    def test_goal_progress_and_profit_count_money_taken_out(self):
        r = rows(("2026-10-01", "deposit", 1000, "main"), ("2026-11-10", "goal", 500, "main"),
                 ("2026-11-10", "spend", 200, "main"), ("2026-11-18", "equity", 1000, "main"))
        out = reg.status(r, 1000, 30, 100000)
        self.assertEqual(out["profit_to_date"], 700)  # 1000 now + 700 out - 1000 in
        self.assertEqual(out["set_aside_for_goal"], 500)
        self.assertEqual(out["goal_progress_pct"], 0.5)
        self.assertEqual(out["goal_left"], 99500)

    def test_latest_snapshot_per_account_wins_and_accounts_add_up(self):
        r = rows(("2026-11-01", "equity", 500, "a"), ("2026-11-02", "equity", 600, "b"), ("2026-11-18", "equity", 700, "a"))
        self.assertEqual(reg.status(r, 100, 30, 100000)["equity_now"], 1300)

    def test_bad_kind_in_file_is_a_clear_error(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "r.csv"
            p.write_text("date,kind,amount_usd,account,note\n2026-11-18,bonus,10,main,\n")
            with self.assertRaises(ValueError) as cm:
                reg.read_rows(p)
            self.assertIn("kind must be one of", str(cm.exception))

    def test_add_then_read_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "sub" / "r.csv"
            reg.append_row(p, {"date": "2026-11-18", "kind": "equity", "amount": 1700.0, "account": "main", "note": "after the loss"})
            got = reg.read_rows(p)
            self.assertEqual(got[0]["amount"], 1700.0)
            self.assertEqual(got[0]["note"], "after the loss")

    def test_spend_pct_out_of_range_is_rejected(self):
        with self.assertRaises(SystemExit):
            reg.parse_args(["status", "--spend-pct", "150"])


class LotGate(unittest.TestCase):
    NOW = datetime(2026, 11, 18, 12, 0, tzinfo=timezone.utc)

    def assess(self, extra, trades=()):
        a = rc.parse_args(["--journal", "/nonexistent/j.csv", "--now", "2026-11-18T12:00:00", *extra])
        return rc.assess(list(trades), self.NOW, a)

    def test_lot_above_cap_is_stop(self):
        out = self.assess(["--lot", "0.2", "--stop-points", "20", "--max-lot", "0.10"])
        self.assertEqual(out["state"], "STOP")
        self.assertFalse(out["lot_gate"]["ok"])

    def test_risk_above_trade_limit_is_stop(self):
        out = self.assess(["--lot", "0.05", "--stop-points", "20", "--max-lot", "0.10", "--max-trade-risk", "35"])
        self.assertEqual(out["state"], "STOP")
        self.assertEqual(out["lot_gate"]["risk_usd_at_lot"], 100.0)

    def test_small_lot_passes_the_gate(self):
        out = self.assess(["--lot", "0.02", "--stop-points", "15", "--max-lot", "0.10", "--max-trade-risk", "35"])
        self.assertEqual(out["state"], "GO")
        self.assertTrue(out["lot_gate"]["ok"])

    def test_good_day_halves_the_cap(self):
        prev = [{"when": datetime(2026, 11, 17, 10, 0, tzinfo=timezone.utc), "result": 250.0}]
        out = self.assess(["--max-lot", "0.10", "--half-after-win", "200", "--lot", "0.08", "--stop-points", "5"], prev)
        self.assertEqual(out["lot_cap_today"], 0.05)
        self.assertEqual(out["state"], "STOP")
        self.assertTrue(any("halved" in r for r in out["reasons"]))

    def test_good_day_rule_off_by_default(self):
        prev = [{"when": datetime(2026, 11, 17, 10, 0, tzinfo=timezone.utc), "result": 250.0}]
        self.assertEqual(self.assess(["--max-lot", "0.10"], prev)["lot_cap_today"], 0.10)

    def test_small_win_does_not_halve(self):
        prev = [{"when": datetime(2026, 11, 17, 10, 0, tzinfo=timezone.utc), "result": 50.0}]
        self.assertEqual(self.assess(["--max-lot", "0.10", "--half-after-win", "200"], prev)["lot_cap_today"], 0.10)


if __name__ == "__main__":
    unittest.main()
