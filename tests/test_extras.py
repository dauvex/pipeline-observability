"""Modified z-score outlier detection, export helpers and config validation."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from observe import anomaly, export, recorder  # noqa: E402
from observe.config import ConfigError, SloTargets, load_config  # noqa: E402


class AnomalyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tmpdir = Path(self.tmp.name).resolve()

    def tearDown(self):
        self.tmp.cleanup()

    def test_mad_of_a_steady_series(self):
        values = [10, 10, 10, 10, 10]
        self.assertEqual(anomaly.median_absolute_deviation(values), 0.0)

    def test_mad_ignores_one_extreme_point(self):
        values = [10, 11, 10, 12, 10, 100]
        self.assertLess(anomaly.median_absolute_deviation(values), 3)

    def test_steady_series_scores_zero_and_a_jump_scores_high(self):
        self.assertEqual(anomaly.modified_z(10, [10, 10, 10]), 0.0)
        self.assertGreater(anomaly.modified_z(50, [10, 10, 10]), 3.5)

    def test_needs_history(self):
        result = anomaly.flag_latest([1, 2])
        self.assertFalse(result["flagged"])
        self.assertIn("not enough history", result["reason"])

    def test_flags_a_large_jump(self):
        values = [10, 10.2, 9.8, 10.1, 9.9, 10.0, 40]
        self.assertTrue(anomaly.flag_latest(values)["flagged"])

    def test_steady_series_is_not_flagged(self):
        values = [10, 10.1, 9.9, 10.05, 9.95, 10.0]
        self.assertFalse(anomaly.flag_latest(values)["flagged"])

    def test_scan_reads_durations_from_the_table(self):
        conn = recorder.connect(self.tmpdir / "a.db")
        try:
            base = datetime(2026, 12, 1, 0, 0, 0)
            for idx, seconds in enumerate([10, 10, 11, 9, 10, 300]):
                started = base + timedelta(days=idx)
                conn.execute(
                    "INSERT INTO runs (run_id, pipeline, started_at, finished_at, status, rows_out)"
                    " VALUES (?,?,?,?,?,?)",
                    (
                        f"r{idx}",
                        "p",
                        started.isoformat(timespec="seconds"),
                        (started + timedelta(seconds=seconds)).isoformat(timespec="seconds"),
                        "success",
                        100,
                    ),
                )
            conn.commit()
            result = anomaly.scan(conn, "p")
            self.assertTrue(result["duration"]["flagged"])
            self.assertTrue(any("p duration" in line for line in anomaly.describe(result)))
        finally:
            conn.close()


class ExportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.conn = recorder.connect(self.dir / "e.db")
        self.conn.execute(
            "INSERT INTO runs (run_id, pipeline, started_at, finished_at, status, rows_out,"
            " bytes_scanned) VALUES ('r1','p','2026-12-01T00:00:00','2026-12-01T00:01:00',"
            "'success',10,0)"
        )
        self.conn.commit()

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def test_csv_has_header_and_row(self):
        text = export.runs_csv(self.conn)
        lines = text.strip().splitlines()
        self.assertEqual(lines[0].split(",")[0], "run_id")
        self.assertIn("r1", lines[1])

    def test_json_round_trips(self):
        payload = json.loads(export.runs_json(self.conn))
        self.assertEqual(payload[0]["pipeline"], "p")

    def test_write_export_csv_and_json(self):
        csv_path = self.dir / "out" / "runs.csv"
        self.assertEqual(export.write_export(self.conn, csv_path), 1)
        self.assertTrue(csv_path.exists())
        json_path = self.dir / "out" / "runs.json"
        export.write_export(self.conn, json_path, fmt="json")
        self.assertEqual(json.loads(json_path.read_text(encoding="utf-8"))[0]["run_id"], "r1")

    def test_unknown_format_rejected(self):
        with self.assertRaises(ValueError):
            export.write_export(self.conn, self.dir / "x.parquet", fmt="parquet")

    def test_filter_by_pipeline(self):
        self.assertEqual(export.fetch_runs(self.conn, pipeline="other"), [])


class ConfigTest(unittest.TestCase):
    def test_repo_config_loads(self):
        cfg = load_config()
        self.assertEqual(cfg.price_per_tb, 6.25)
        self.assertEqual(cfg.budget_usd_monthly, 50.0)
        self.assertEqual(cfg.slo.p95_max_s, 60.0)

    def test_missing_file_uses_defaults(self):
        tmp = tempfile.TemporaryDirectory()
        cfg = load_config(path=Path(tmp.name) / "none.json", root=tmp.name)
        self.assertEqual(cfg.db, Path(tmp.name).resolve() / "build" / "observability.db")
        tmp.cleanup()

    def test_unknown_key_rejected(self):
        tmp = tempfile.TemporaryDirectory()
        path = Path(tmp.name) / "c.json"
        path.write_text('{"budget": 10}', encoding="utf-8")
        with self.assertRaises(ConfigError):
            load_config(path=path, root=tmp.name)
        tmp.cleanup()

    def test_slo_bounds(self):
        with self.assertRaises(ConfigError):
            SloTargets(success_rate_min=1.2)
        with self.assertRaises(ConfigError):
            SloTargets(p95_max_s=0)


if __name__ == "__main__":
    unittest.main()