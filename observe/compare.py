"""Period comparison.

"Did this week get worse?" is the question a status update actually asks, and a
single aggregate table cannot answer it. These helpers compute the same four
numbers for two windows and the delta between them.
"""
from __future__ import annotations

import statistics
from datetime import datetime, timedelta, timezone

from .cost import cost_usd
from .metrics import percentile


def _window(now: datetime, days: int, offset_days: int = 0) -> tuple[str, str]:
    end = now - timedelta(days=offset_days)
    start = end - timedelta(days=days)
    return start.isoformat(timespec="seconds"), end.isoformat(timespec="seconds")


def _durations(rows) -> list[float]:
    out = []
    for row in rows:
        if not row["finished_at"]:
            continue
        start = datetime.fromisoformat(row["started_at"])
        end = datetime.fromisoformat(row["finished_at"])
        out.append((end - start).total_seconds())
    return out


def period(conn, pipeline: str, start: str, end: str, price_per_tb: float = 6.25) -> dict:
    rows = conn.execute(
        "SELECT * FROM runs WHERE pipeline=? AND started_at>=? AND started_at<?",
        (pipeline, start, end),
    ).fetchall()
    successes = sum(1 for row in rows if row["status"] == "success")
    durations = _durations(rows)
    volumes = [row["rows_out"] for row in rows if row["rows_out"]]
    cost = sum(cost_usd(row["bytes_scanned"], price_per_tb) for row in rows if row["bytes_scanned"])
    return {
        "runs": len(rows),
        "success_rate": (successes / len(rows)) if rows else 0.0,
        "p50_s": round(percentile(durations, 50), 2),
        "p95_s": round(percentile(durations, 95), 2),
        "rows_median": statistics.median(volumes) if volumes else 0.0,
        "cost_usd": round(cost, 4),
    }


def _delta_pct(current: float, previous: float) -> float | None:
    if not previous:
        return None
    return round((current - previous) / previous * 100, 1)


def week_over_week(
    conn,
    pipeline: str,
    *,
    now: datetime | None = None,
    days: int = 7,
    price_per_tb: float = 6.25,
) -> dict:
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    cur_start, cur_end = _window(now, days)
    prev_start, prev_end = _window(now, days, offset_days=days)
    current = period(conn, pipeline, cur_start, cur_end, price_per_tb)
    previous = period(conn, pipeline, prev_start, prev_end, price_per_tb)
    return {
        "pipeline": pipeline,
        "window_days": days,
        "current": current,
        "previous": previous,
        "delta_pct": {
            "runs": _delta_pct(current["runs"], previous["runs"]),
            "success_rate": _delta_pct(current["success_rate"], previous["success_rate"]),
            "p95_s": _delta_pct(current["p95_s"], previous["p95_s"]),
            "cost_usd": _delta_pct(current["cost_usd"], previous["cost_usd"]),
        },
    }


def _fmt_pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value:+.1f}%"


def compare_markdown(results: list[dict]) -> str:
    if not results:
        return "No comparable history."
    lines = [
        "| pipeline | runs (prev) | success (prev) | p95 (prev) | cost (prev) |",
        "|---|---|---|---|---|",
    ]
    for item in results:
        cur, prev, delta = item["current"], item["previous"], item["delta_pct"]
        lines.append(
            f"| {item['pipeline']} | {cur['runs']} ({prev['runs']}, {_fmt_pct(delta['runs'])}) | "
            f"{cur['success_rate']:.1%} ({prev['success_rate']:.1%}, "
            f"{_fmt_pct(delta['success_rate'])}) | "
            f"{cur['p95_s']:.1f}s ({prev['p95_s']:.1f}s, {_fmt_pct(delta['p95_s'])}) | "
            f"${cur['cost_usd']:.2f} (${prev['cost_usd']:.2f}, {_fmt_pct(delta['cost_usd'])}) |"
        )
    return "\n".join(lines)