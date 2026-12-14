from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from observe import cost, metrics, recorder   # noqa: E402

TB = 1024 ** 4


class CostTest(unittest.TestCase):
    def test_one_tb_costs_the_configured_rate(self):
        self.assertAlmostEqual(cost.cost_usd(TB), 6.25, places=2)

    def test_zero_and_negative_are_free(self):
        self.assertEqual(cost.cost_usd(0), 0.0)
        self.assertEqual(cost.cost_usd(-5), 0.0)

    def test_optimisation_reports_savings(self):
        result = cost.optimisation(10 * TB // 4, 10 * TB // 16)
        self.assertGreater(result["saved_usd"], 0)
        self.assertEqual(result["saved_pct"], 75.0)


class PercentileTest(unittest.TestCase):
    def test_interpolation(self):
        self.assertEqual(metrics.percentile([10, 20], 50), 15)
        self.assertEqual(metrics.percentile([10], 95), 10)
        self.assertEqual(metrics.percentile([], 95), 0)

    def test_p95_above_p50_for_skewed_data(self):
        data = [1, 1, 2, 2, 3, 4, 50]
        self.assertGreater(metrics.percentile(data, 95), metrics.percentile(data, 50))


class RecorderTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.conn = recorder.connect(Path(self.tmp.name) / "o.db")

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def test_records_success_and_failure(self):
        with recorder.record(self.conn, "p1") as run:
            run.rows_out = 100
            run.bytes_scanned = TB
        try:
            with recorder.record(self.conn, "p1"):
                raise RuntimeError("boom")
        except RuntimeError:
            pass
        s = metrics.sla(self.conn, "p1")
        self.assertEqual(s.runs, 2)
        self.assertEqual(s.successes, 1)
        self.assertAlmostEqual(s.success_rate, 0.5)
        self.assertAlmostEqual(s.cost_usd_30d, 6.25, places=2)

    def test_drift_flags_a_spike(self):
        import datetime as dt

        base = dt.datetime(2026, 12, 1, 3, 0, 0)
        for i in range(7):
            self.conn.execute(
                "INSERT INTO runs (run_id, pipeline, started_at, finished_at, status, rows_out)"
                " VALUES (?,?,?,?,?,?)",
                (f"r{i}", "p2", (base + dt.timedelta(days=i)).isoformat(),
                 (base + dt.timedelta(days=i, seconds=10)).isoformat(), "success", 1000),
            )
        self.conn.execute(
            "INSERT INTO runs (run_id, pipeline, started_at, finished_at, status, rows_out)"
            " VALUES (?,?,?,?,?,?)",
            ("rlast", "p2", (base + dt.timedelta(days=8)).isoformat(),
             (base + dt.timedelta(days=8, seconds=10)).isoformat(), "success", 50),
        )
        result = metrics.drift(self.conn, "p2")
        self.assertTrue(result["flagged"])
        self.assertLess(result["delta_pct"], 0)


if __name__ == "__main__":
    unittest.main()
