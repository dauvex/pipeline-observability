"""Run recorder: one row per execution."""
from __future__ import annotations

import sqlite3
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

DDL = """
CREATE TABLE IF NOT EXISTS runs (
    run_id        TEXT PRIMARY KEY,
    pipeline      TEXT NOT NULL,
    started_at    TEXT NOT NULL,
    finished_at   TEXT,
    status        TEXT NOT NULL,
    rows_out      INTEGER DEFAULT 0,
    bytes_scanned INTEGER DEFAULT 0,
    error         TEXT
);
"""


def connect(path: str | Path) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(DDL)
    return conn


@contextmanager
def record(conn: sqlite3.Connection, pipeline: str, run_id: str | None = None):
    """Record a run block. Usage:

        with record(conn, "pipeline") as run:
            run.rows_out = 1200
            run.bytes_scanned = 2_000_000_000
    """
    handle = _RunHandle(pipeline, run_id or uuid.uuid4().hex[:12])
    conn.execute(
        "INSERT INTO runs (run_id, pipeline, started_at, status) VALUES (?,?,?,?)",
        (handle.run_id, pipeline, handle.started_iso, "running"),
    )
    conn.commit()
    started = time.perf_counter()
    try:
        yield handle
    except Exception as exc:  # noqa: BLE001
        handle.status = "failed"
        handle.error = str(exc)
        raise
    finally:
        handle.duration_s = time.perf_counter() - started
        conn.execute(
            "UPDATE runs SET finished_at=?, status=?, rows_out=?, bytes_scanned=?, error=?"
            " WHERE run_id=?",
            (
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
                handle.status,
                handle.rows_out,
                handle.bytes_scanned,
                handle.error,
                handle.run_id,
            ),
        )
        conn.commit()


class _RunHandle:
    def __init__(self, pipeline: str, run_id: str):
        self.pipeline = pipeline
        self.run_id = run_id
        self.started_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.status = "success"
        self.rows_out = 0
        self.bytes_scanned = 0
        self.error: str | None = None
        self.duration_s = 0.0
