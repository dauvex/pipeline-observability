"""Export the run history.

Two formats, both plain: CSV for a spreadsheet, JSON for anything scripted. The
point is that the numbers are not locked inside a report renderer.
"""
from __future__ import annotations

import csv
import io
import json

COLUMNS = (
    "run_id",
    "pipeline",
    "started_at",
    "finished_at",
    "status",
    "rows_out",
    "bytes_scanned",
    "error",
)


def fetch_runs(conn, pipeline: str | None = None, limit: int = 1000) -> list[dict]:
    if pipeline:
        rows = conn.execute(
            "SELECT * FROM runs WHERE pipeline=? ORDER BY started_at DESC LIMIT ?",
            (pipeline, limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM runs ORDER BY started_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(zip(row.keys(), row)) for row in rows]


def runs_csv(conn, pipeline: str | None = None, limit: int = 1000) -> str:
    rows = fetch_runs(conn, pipeline, limit)
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS)
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def runs_json(conn, pipeline: str | None = None, limit: int = 1000) -> str:
    return json.dumps(fetch_runs(conn, pipeline, limit), indent=2, ensure_ascii=False)


def write_export(conn, path, fmt: str = "csv", pipeline: str | None = None, limit: int = 1000) -> int:
    """Write an export file, return the number of rows written."""
    from pathlib import Path

    rows = fetch_runs(conn, pipeline, limit)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "json":
        path.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    elif fmt == "csv":
        buffer = io.StringIO()
        writer = csv.DictWriter(buffer, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
        path.write_text(buffer.getvalue(), encoding="utf-8")
    else:
        raise ValueError(f"unsupported format {fmt!r}, use 'csv' or 'json'")
    return len(rows)