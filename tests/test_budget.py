"""Budget, projections and per-pipeline spend."""
from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from observe import budget, recorder  # noqa: E402

TB = 1024 ** 4
WHEN = date(2026, 12, 10)


def insert(conn, run_id, pipeline, started, scanned):
    conn.execute(
        "INSERT INTO runs (run_id, pipeline, started_at, finished_at, status, rows_out, bytes_scanned)"
        " VALUES (?,?,?,?,?,?,?)",
        (run_id, pipeline, started, started, "success", 100, scanned),
    )
    conn.commit()


class BudgetTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.conn = recorder.connect(Path(self.tmp.name) / "b.db")
        insert(self.conn, "a1", "daily", "2026-12-02T01:00:00", TB)          # $6.25
        insert(self.conn, "a2", "daily", "2026-12-09T01:00:00", TB // 2)     # $3.125
        insert(self.conn, "b1", "hourly", "2026-11-30T01:00:00", 4 * TB)     # previous month
        insert(self.conn, "b2", "hourly", "2026-12-05T01:00:00", TB // 4)    # $1.5625

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def test_month_to_date_ignores_other_months(self):
        spend = budget.month_to_date_spend(self.conn, 6.25, WHEN)
        self.assertAlmostEqual(spend, 6.25 + 3.125 + 1.5625, places=4)

    def test_projection_extrapolates_to_month_end(self):
        self.assertAlmostEqual(budget.projection(10.0, WHEN), 31.0, places=2)

    def test_by_pipeline_sorted_by_cost(self):
        rows = budget.by_pipeline(self.conn, 6.25, WHEN)
        self.assertEqual(rows[0]["pipeline"], "daily")
        self.assertGreater(rows[0]["cost_usd"], rows[1]["cost_usd"])
        self.assertEqual(rows[0]["runs"], 2)

    def test_status_flags_overrun(self):
        tight = budget.status(self.conn, 6.25, 20.0, WHEN)
        self.assertFalse(tight["on_track"])          # projection 31 > 20
        roomy = budget.status(self.conn, 6.25, 200.0, WHEN)
        self.assertTrue(roomy["on_track"])
        self.assertEqual(roomy["used_pct"], 5.5)

    def test_markdown_contains_totals_and_rows(self):
        text = budget.budget_markdown(
            budget.status(self.conn, 6.25, 50.0, WHEN),
            budget.by_pipeline(self.conn, 6.25, WHEN),
        )
        self.assertIn("2026-12", text)
        self.assertIn("daily", text)
        self.assertIn("| pipeline |", text)

    def test_days_in_month_handles_december(self):
        self.assertEqual(budget.days_in_month(WHEN), 31)
        self.assertEqual(budget.days_in_month(date(2026, 2, 3)), 28)


if __name__ == "__main__":
    unittest.main()