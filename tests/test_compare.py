"""Week over week comparison."""
from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from observe import compare, recorder  # noqa: E402

NOW = datetime(2026, 12, 14, 12, 0, 0)


def insert(conn, run_id, pipeline, started, duration_s, status="success", rows=100, scanned=0):
    finished = started + timedelta(seconds=duration_s)
    conn.execute(
        "INSERT INTO runs (run_id, pipeline, started_at, finished_at, status, rows_out, bytes_scanned)"
        " VALUES (?,?,?,?,?,?,?)",
        (
            run_id,
            pipeline,
            started.isoformat(timespec="seconds"),
            finished.isoformat(timespec="seconds"),
            status,
            rows,
            scanned,
        ),
    )
    conn.commit()


class CompareTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.conn = recorder.connect(Path(self.tmp.name) / "c.db")

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def test_period_counts_only_its_window(self):
        insert(self.conn, "r1", "p", datetime(2026, 12, 10, 1), 10)
        insert(self.conn, "r2", "p", datetime(2026, 11, 20, 1), 10)
        result = compare.period(
            self.conn, "p", "2026-12-08T00:00:00", "2026-12-15T00:00:00"
        )
        self.assertEqual(result["runs"], 1)
        self.assertEqual(result["p95_s"], 10.0)

    def test_success_rate_and_empty_window(self):
        insert(self.conn, "r1", "p", datetime(2026, 12, 10, 1), 5)
        insert(self.conn, "r2", "p", datetime(2026, 12, 11, 1), 5, status="failed")
        result = compare.period(self.conn, "p", "2026-12-08T00:00:00", "2026-12-15T00:00:00")
        self.assertAlmostEqual(result["success_rate"], 0.5)
        empty = compare.period(self.conn, "p", "2020-01-01T00:00:00", "2020-01-02T00:00:00")
        self.assertEqual(empty["runs"], 0)
        self.assertEqual(empty["success_rate"], 0.0)

    def test_week_over_week_reports_deltas(self):
        insert(self.conn, "old1", "p", NOW - timedelta(days=10), 20)
        insert(self.conn, "old2", "p", NOW - timedelta(days=9), 20)
        insert(self.conn, "new1", "p", NOW - timedelta(days=2), 40)
        result = compare.week_over_week(self.conn, "p", now=NOW)
        self.assertEqual(result["current"]["runs"], 1)
        self.assertEqual(result["previous"]["runs"], 2)
        self.assertEqual(result["delta_pct"]["runs"], -50.0)
        self.assertEqual(result["delta_pct"]["p95_s"], 100.0)

    def test_delta_is_none_when_previous_is_empty(self):
        insert(self.conn, "new1", "p", NOW - timedelta(days=1), 10)
        result = compare.week_over_week(self.conn, "p", now=NOW)
        self.assertIsNone(result["delta_pct"]["runs"])

    def test_markdown_renders_each_pipeline(self):
        insert(self.conn, "new1", "p", NOW - timedelta(days=1), 10)
        text = compare.compare_markdown([compare.week_over_week(self.conn, "p", now=NOW)])
        self.assertIn("| p |", text)
        self.assertIn("n/a", text)

    def test_markdown_handles_no_history(self):
        self.assertEqual(compare.compare_markdown([]), "No comparable history.")


if __name__ == "__main__":
    unittest.main()