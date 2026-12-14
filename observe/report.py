"""Render build/report.md from the run history.

    python -m observe.report
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

from . import cost as cost_mod
from . import metrics, recorder

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "build" / "observability.db"


def render(conn, *, db_label: str = "build/observability.db") -> str:
    names = metrics.pipelines(conn)
    lines = [
        "# Pipeline health report",
        "",
        f"_Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')} from `{db_label}`_",
        "",
        "## SLO summary",
        "",
        "| pipeline | runs | success | p50 | p95 | rows (median) | cost / history |",
        "|---|---|---|---|---|---|---|",
    ]
    for name in names:
        s = metrics.sla(conn, name)
        lines.append(
            f"| {s.pipeline} | {s.runs} | {s.success_rate * 100:.1f}% | {s.p50_s:.1f}s | "
            f"{s.p95_s:.1f}s | {s.rows_median:,.0f} | ${s.cost_usd_30d:.2f} |"
        )

    lines += ["", "## Volume drift (latest vs previous 7 runs)", ""]
    flagged = 0
    for name in names:
        d = metrics.drift(conn, name)
        mark = "**flagged**" if d["flagged"] else "ok"
        if d["flagged"]:
            flagged += 1
        lines.append(
            f"- `{name}`: latest {d['latest']:,} vs baseline {d['baseline']:,.0f} "
            f"({d['delta_pct']:+.1f}%) — {mark}"
        )

    lines += ["", "## 14-day volume trend", ""]
    for name in names:
        series = metrics.daily_series(conn, name, days=14)
        if series:
            lines.append(f"- `{name}` {metrics.sparkline([n for _, n in series])}  "
                         f"({series[0][0]} → {series[-1][0]})")

    total = sum(metrics.sla(conn, n).cost_usd_30d for n in names)
    lines += [
        "",
        "## Cost",
        "",
        f"- Total recorded scan cost: **${total:.2f}** at ${cost_mod.DEFAULT_PRICE_PER_TB}/TB",
        f"- Pipelines with volume drift flagged: **{flagged}**",
        "",
        "_Rate assumption: BigQuery on-demand scanning. Verify current pricing before quoting._",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    argv = argv or sys.argv[1:]
    db = Path(argv[0]) if argv else DEFAULT_DB
    conn = recorder.connect(db)
    text = render(conn, db_label=str(db))
    out = ROOT / "build" / "report.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(text)
    print(f"\nwritten to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
