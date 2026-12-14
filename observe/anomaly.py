"""Outlier detection with a median absolute deviation score.

Why MAD and not a mean/stdev z-score: one 40-minute run drags the mean and
inflates the standard deviation enough to hide itself. The median refuses to
move, and 1.4826 * MAD is the consistent estimator of sigma for normal data, so
the score stays readable ("3.5 sigma") without assuming much.
"""
from __future__ import annotations

import statistics
from datetime import datetime

MAD_TO_SIGMA = 1.4826


def median_absolute_deviation(values: list[float]) -> float:
    if not values:
        return 0.0
    median = statistics.median(values)
    deviations = [abs(value - median) for value in values]
    return statistics.median(deviations)


def modified_z(value: float, values: list[float]) -> float:
    """|0.6745 * (x - median) / MAD|, the usual modified z-score.

    A steady series has MAD 0, which would make the score 0 for every input and
    hide the one run that broke the pattern. In that case fall back to a relative
    distance from the median, scaled so the 3.5 threshold keeps its meaning.
    """
    if not values:
        return 0.0
    median = statistics.median(values)
    mad = median_absolute_deviation(values)
    if mad == 0:
        if value == median:
            return 0.0
        scale = abs(median) or 1.0
        return abs(value - median) / scale * 10.0
    return abs(0.6745 * (value - median) / mad)


def flag_latest(values: list[float], threshold: float = 3.5) -> dict:
    """Score the most recent value against everything before it."""
    if len(values) < 4:
        return {"score": 0.0, "flagged": False, "reason": "not enough history"}
    history = values[:-1]
    latest = values[-1]
    score = modified_z(latest, history)
    return {
        "score": round(score, 2),
        "flagged": score > threshold,
        "reason": f"score vs median {statistics.median(history):.1f}",
    }


def scan(conn, pipeline: str, threshold: float = 3.5, limit: int = 60) -> dict:
    """Check the latest duration and row count for this pipeline."""
    rows = conn.execute(
        "SELECT started_at, finished_at, rows_out FROM runs WHERE pipeline=? "
        "ORDER BY started_at DESC LIMIT ?",
        (pipeline, limit),
    ).fetchall()
    rows = list(reversed(rows))
    durations = []
    for row in rows:
        if row["finished_at"]:
            durations.append(
                (
                    datetime.fromisoformat(row["finished_at"])
                    - datetime.fromisoformat(row["started_at"])
                ).total_seconds()
            )
    volumes = [row["rows_out"] for row in rows if row["rows_out"] is not None]
    return {
        "pipeline": pipeline,
        "duration": flag_latest(durations, threshold),
        "volume": flag_latest(volumes, threshold),
    }


def describe(result: dict) -> list[str]:
    """One line per flagged signal, empty when the pipeline looks normal."""
    lines = []
    for signal in ("duration", "volume"):
        item = result.get(signal, {})
        if item.get("flagged"):
            lines.append(f"{result['pipeline']} {signal}: score {item['score']} ({item['reason']})")
    return lines