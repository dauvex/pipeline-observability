"""Deterministic synthetic history: 21 days, two pipelines, one bad day each."""
from __future__ import annotations

import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from observe import recorder  # noqa: E402

GB = 1024 ** 3


def seed(db: Path | None = None, days: int = 21, seed_value: int = 7) -> Path:
    db = db or ROOT / "build" / "observability.db"
    if db.exists():
        db.unlink()
    conn = recorder.connect(db)
    rng = random.Random(seed_value)
    start = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days)

    for day in range(days):
        stamp = start + timedelta(days=day)
        # pipeline 1: daily batch
        failed = day == 9
        duration = rng.uniform(35, 55) if not failed else rng.uniform(4, 9)
        rows = rng.randint(950, 1400) if not failed else 0
        if day == 15:                      # optimisation landed: scan dropped 4x
            scanned = 3 * GB
        else:
            scanned = 12 * GB
        _insert(conn, "product_price_daily", stamp, duration, "failed" if failed else "success",
                rows, scanned, "warehouse timeout" if failed else None)

        # pipeline 2: hourly partner feed (3 runs/day for brevity)
        for slot in range(3):
            stamp2 = stamp + timedelta(hours=6 * slot + 1)
            ok = not (day == 12 and slot == 2)
            _insert(conn, "partner_feed_hourly", stamp2, rng.uniform(8, 22), "success" if ok else "failed",
                    rng.randint(320, 480) if ok else 0, 1 * GB, None if ok else "HTTP 503 from partner")

    conn.commit()
    return db


def _insert(conn, pipeline, stamp, duration_s, status, rows, scanned, error):
    run_id = f"{pipeline[:6]}-{stamp.strftime('%Y%m%d%H%M%S')}"
    conn.execute(
        "INSERT INTO runs (run_id, pipeline, started_at, finished_at, status, rows_out,"
        " bytes_scanned, error) VALUES (?,?,?,?,?,?,?,?)",
        (
            run_id,
            pipeline,
            stamp.isoformat(timespec="seconds"),
            (stamp + timedelta(seconds=duration_s)).isoformat(timespec="seconds"),
            status,
            rows,
            scanned,
            error,
        ),
    )


if __name__ == "__main__":
    path = seed()
    print(f"seeded {path}")
