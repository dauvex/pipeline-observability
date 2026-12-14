"""Metrics over the run history."""
from __future__ import annotations

import sqlite3
import statistics
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass
class PipelineSla:
    pipeline: str
    runs: int
    successes: int
    p50_s: float
    p95_s: float
    rows_median: float
    cost_usd_30d: float

    @property
    def success_rate(self) -> float:
        return 0.0 if not self.runs else self.successes / self.runs


def percentile(values: list[float], pct: float) -> float:
    """Linear-interpolated percentile (pct in 0..100)."""
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (pct / 100) * (len(ordered) - 1)
    low = int(rank)
    high = min(low + 1, len(ordered) - 1)
    weight = rank - low
    return ordered[low] * (1 - weight) + ordered[high] * weight


def _durations(conn: sqlite3.Connection, pipeline: str) -> list[float]:
    rows = conn.execute(
        "SELECT started_at, finished_at FROM runs WHERE pipeline=? AND finished_at IS NOT NULL",
        (pipeline,),
    ).fetchall()
    out = []
    for row in rows:
        start = datetime.fromisoformat(row["started_at"])
        end = datetime.fromisoformat(row["finished_at"])
        out.append((end - start).total_seconds())
    return out


def pipelines(conn: sqlite3.Connection) -> list[str]:
    return [r[0] for r in conn.execute("SELECT DISTINCT pipeline FROM runs ORDER BY pipeline")]


def sla(conn: sqlite3.Connection, pipeline: str, *, price_per_tb: float = 6.25) -> PipelineSla:
    from .cost import cost_usd

    rows = conn.execute("SELECT * FROM runs WHERE pipeline=?", (pipeline,)).fetchall()
    successes = sum(1 for r in rows if r["status"] == "success")
    durations = _durations(conn, pipeline)
    volumes = [r["rows_out"] for r in rows if r["rows_out"]]
    cost = sum(cost_usd(r["bytes_scanned"], price_per_tb) for r in rows if r["bytes_scanned"])
    return PipelineSla(
        pipeline=pipeline,
        runs=len(rows),
        successes=successes,
        p50_s=percentile(durations, 50),
        p95_s=percentile(durations, 95),
        rows_median=statistics.median(volumes) if volumes else 0.0,
        cost_usd_30d=cost,
    )


def drift(conn: sqlite3.Connection, pipeline: str, window: int = 7) -> dict:
    """Compare the latest run's row count with the median of the previous `window` runs."""
    rows = conn.execute(
        "SELECT rows_out FROM runs WHERE pipeline=? AND status='success' ORDER BY started_at DESC"
        " LIMIT ?",
        (pipeline, window + 1),
    ).fetchall()
    values = [r["rows_out"] for r in rows]
    if len(values) < 2:
        return {"baseline": 0, "latest": values[0] if values else 0, "delta_pct": 0.0, "flagged": False}
    latest = values[0]
    baseline = statistics.median(values[1:])
    delta = 0.0 if not baseline else (latest - baseline) / baseline * 100
    return {
        "baseline": baseline,
        "latest": latest,
        "delta_pct": round(delta, 1),
        "flagged": abs(delta) > 30,
    }


def sparkline(values: list[float], width: int = 28) -> str:
    if not values:
        return ""
    blocks = "▁▂▃▄▅▆▇█"
    tail = values[-width:]
    low, high = min(tail), max(tail)
    span = (high - low) or 1
    return "".join(blocks[int((v - low) / span * (len(blocks) - 1))] for v in tail)


def daily_series(conn: sqlite3.Connection, pipeline: str, days: int = 14) -> list[tuple[str, int]]:
    since = (datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=days)).isoformat()
    rows = conn.execute(
        "SELECT substr(started_at,1,10) d, SUM(rows_out) n FROM runs"
        " WHERE pipeline=? AND started_at>=? GROUP BY d ORDER BY d",
        (pipeline, since),
    ).fetchall()
    return [(r["d"], r["n"] or 0) for r in rows]
