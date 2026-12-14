"""Monthly spend against a budget.

The question this answers is not "what did this cost" but "are we going to
overrun, and which pipeline is doing it". Both are queries over `bytes_scanned`
plus the price the team actually pays.
"""
from __future__ import annotations

from datetime import date, datetime, timezone

from .cost import cost_usd


def _month_prefix(when: date | None = None) -> str:
    when = when or datetime.now(timezone.utc).date()
    return when.strftime("%Y-%m")


def month_to_date_spend(conn, price_per_tb: float, when: date | None = None) -> float:
    prefix = _month_prefix(when)
    rows = conn.execute(
        "SELECT bytes_scanned FROM runs WHERE substr(started_at, 1, 7) = ?", (prefix,)
    ).fetchall()
    return round(sum(cost_usd(row[0], price_per_tb) for row in rows if row[0]), 4)


def day_of_month(when: date | None = None) -> int:
    when = when or datetime.now(timezone.utc).date()
    return when.day


def days_in_month(when: date | None = None) -> int:
    when = when or datetime.now(timezone.utc).date()
    if when.month == 12:
        nxt = date(when.year + 1, 1, 1)
    else:
        nxt = date(when.year, when.month + 1, 1)
    return (nxt - date(when.year, when.month, 1)).days


def projection(spend: float, when: date | None = None) -> float:
    """Straight-line projection to the end of the month."""
    elapsed = day_of_month(when)
    if elapsed <= 0:
        return round(spend, 4)
    return round(spend / elapsed * days_in_month(when), 2)


def by_pipeline(conn, price_per_tb: float, when: date | None = None) -> list[dict]:
    prefix = _month_prefix(when)
    rows = conn.execute(
        "SELECT pipeline, COUNT(*), SUM(bytes_scanned) FROM runs "
        "WHERE substr(started_at, 1, 7) = ? GROUP BY pipeline ORDER BY 3 DESC",
        (prefix,),
    ).fetchall()
    out = []
    for pipeline, runs, scanned in rows:
        spend = cost_usd(scanned or 0, price_per_tb)
        out.append(
            {"pipeline": pipeline, "runs": runs, "bytes_scanned": scanned or 0, "cost_usd": spend}
        )
    return out


def status(conn, price_per_tb: float, budget: float, when: date | None = None) -> dict:
    """Spend, projection and headroom for the current month."""
    spend = month_to_date_spend(conn, price_per_tb, when)
    projected = projection(spend, when)
    remaining = round(budget - spend, 4)
    pct = 0.0 if not budget else round(spend / budget * 100, 1)
    return {
        "month": _month_prefix(when),
        "spent_usd": spend,
        "projected_usd": projected,
        "budget_usd": budget,
        "remaining_usd": remaining,
        "used_pct": pct,
        "on_track": projected <= budget,
    }


def budget_markdown(status_dict: dict, breakdown: list[dict]) -> str:
    s = status_dict
    head = (
        f"**{s['month']}**: spent ${s['spent_usd']:.2f} of ${s['budget_usd']:.2f} "
        f"({s['used_pct']:.1f}%). Projection ${s['projected_usd']:.2f}, "
        f"{'within budget' if s['on_track'] else 'over budget'}."
    )
    lines = [head, "", "| pipeline | runs | bytes scanned | cost |", "|---|---|---|---|"]
    for row in breakdown:
        lines.append(
            f"| {row['pipeline']} | {row['runs']} | {row['bytes_scanned']:,} | "
            f"${row['cost_usd']:.2f} |"
        )
    return "\n".join(lines)