"""Run with:  python -m unittest discover -s tests -v"""
import contextlib
import io
import os
import sys
import tempfile
import unittest
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tracker.cli import main
from tracker.models import fmt_money, month_bounds, parse_amount

TODAY = date(2026, 12, 15)


class CliCase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.dir.name, "t.db")

    def tearDown(self):
        self.dir.cleanup()

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["--db", self.db, *args], today=TODAY)
        return code, out.getvalue(), err.getvalue()


class ParsingTests(unittest.TestCase):
    def test_amounts(self):
        self.assertEqual(parse_amount("1,234.5"), 123450)
        self.assertEqual(parse_amount("0.005"), 1)            # half-up rounding
        for bad in ("abc", "0", "-5", "nan", "inf", "99999999999"):
            with self.assertRaises(ValueError):
                parse_amount(bad)

    def test_money_and_months(self):
        self.assertEqual(fmt_money(123456789), "1,234,567.89")
        self.assertEqual(month_bounds("2026-12"), (date(2026, 12, 1), date(2027, 1, 1)))
        with self.assertRaises(ValueError):
            month_bounds("2026-13")


class WorkflowTests(CliCase):
    def test_add_list_delete(self):
        code, out, _ = self.run_cli("add", "450.50", "Food", "lunch", "with", "team", "--date", "2026-12-01")
        self.assertEqual(code, 0)
        self.assertIn("Added #1: 450.50 food", out)
        _, out, _ = self.run_cli("list")
        self.assertIn("lunch with team", out)
        self.assertEqual(self.run_cli("delete", "1")[0], 0)
        self.assertIn("No expenses", self.run_cli("list")[1])
        self.assertEqual(self.run_cli("delete", "1")[0], 1)           # already gone

    def test_bad_input_is_a_clean_error(self):
        code, _, err = self.run_cli("add", "-5", "food")
        self.assertEqual(code, 1)
        self.assertIn("error:", err)
        self.assertEqual(self.run_cli("add", "5", "food", "--date", "2026-02-30")[0], 1)

    def test_summary_budget_and_trend(self):
        self.run_cli("add", "800", "food", "--date", "2026-12-02")
        self.run_cli("add", "300", "transport", "--date", "2026-12-03")
        self.run_cli("add", "1000", "food", "--date", "2026-11-10")
        self.run_cli("budget", "food", "500")
        _, out, _ = self.run_cli("summary")
        self.assertIn("1,100.00", out)                                  # total for December
        self.assertIn("160% OVER", out)                                 # food 800 / 500
        self.assertIn("Projected month", out)
        self.assertIn("vs previous month: +10.0%", out)
        _, out, _ = self.run_cli("trend")
        self.assertIn("2026-11", out) and self.assertIn("2026-12", out)

    def test_csv_roundtrip_with_bad_rows_and_dedup(self):
        src = os.path.join(self.dir.name, "in.csv")
        with open(src, "w", encoding="utf-8") as f:
            f.write("date,amount,category,note\n2026-12-01,100,food,a\n2026-12-02,abc,food,b\nnot-a-date,5,x,c\n2026-12-01,100,food,a\n")
        _, out, _ = self.run_cli("import", src)
        self.assertIn("Imported 1 new, skipped 1 duplicate(s), rejected 2", out)
        dst = os.path.join(self.dir.name, "out.csv")
        self.run_cli("export", dst)
        self.assertEqual(self.run_cli("import", dst)[1].split(",")[0], "Imported 0 new")

    def test_demo_is_idempotent_and_no_command_shows_help(self):
        self.run_cli("demo")
        first = self.run_cli("list")[1].splitlines()[-1]
        self.run_cli("demo")
        self.assertEqual(first, self.run_cli("list")[1].splitlines()[-1])
        code, out, _ = self.run_cli()
        self.assertEqual(code, 0)
        self.assertIn("usage:", out)


if __name__ == "__main__":
    unittest.main()
