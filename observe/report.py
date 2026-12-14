"""Render build/report.md from the run history.

    python -m observe.report
    python -m observe.report --db build/observability.db --out build/status.md

Sections are ordered the way a reviewer reads: are we meeting the target, what
does it cost, did this week get worse, what looks odd, then the trend.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

from . import anomaly, budget as budget_mod, compare, metrics, recorder
from .config import ReportConfig, load_config

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "build" / "observability.db"


def _slo_verdict(sla_value, cfg: ReportConfig) -> str:
    misses = []
    if sla_value.success_rate < cfg.slo.success_rate_min:
        misses.append(
            f"success {sla_value.success_rate:.1%} below {cfg.slo.success_rate_min:.1%}"
        )
    if sla_value.p95_s > cfg.slo.p95_max_s:
        misses.append(f"p95 {sla_value.p95_s:.1f}s above {cfg.slo.p95_max_s:.0f}s")
    return "meets target" if not misses else "; ".join(misses)


def render(conn, cfg: ReportConfig, db_label: str | None = None) -> str:
    names = metrics.pipelines(conn)
    label = db_label or str(cfg.db)
    lines = [
        "# Pipeline health report",
        "",
        f"_Generated {datetime.now(timezone.utc).isoformat(timespec='seconds')} from `{label}`_",
        "",
        "## SLO summary",
        "",
        "| pipeline | runs | success | p50 | p95 | rows (median) | cost / history | verdict |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name in names:
        s = metrics.sla(conn, name, price_per_tb=cfg.price_per_tb)
        lines.append(
            f"| {s.pipeline} | {s.runs} | {s.success_rate * 100:.1f}% | {s.p50_s:.1f}s | "
            f"{s.p95_s:.1f}s | {s.rows_median:,.0f} | ${s.cost_usd_30d:.2f} | "
            f"{_slo_verdict(s, cfg)} |"
        )

    lines += ["", "## This month's budget", ""]
    spend = budget_mod.status(conn, cfg.price_per_tb, cfg.budget_usd_monthly)
    lines.append(budget_mod.budget_markdown(spend, budget_mod.by_pipeline(conn, cfg.price_per_tb)))

    lines += ["", "## Week over week (7 days vs the 7 before)", ""]
    comparison = [
        compare.week_over_week(conn, name, price_per_tb=cfg.price_per_tb) for name in names
    ]
    lines.append(compare.compare_markdown(comparison))

    lines += ["", "## Volume drift (latest vs previous 7 runs)", ""]
    flagged = 0
    for name in names:
        d = metrics.drift(conn, name)
        mark = "**flagged**" if d["flagged"] else "ok"
        if d["flagged"]:
            flagged += 1
        lines.append(
            f"- `{name}`: latest {d['latest']:,} vs baseline {d['baseline']:,.0f} "
            f"({d['delta_pct']:+.1f}%) - {mark}"
        )

    lines += ["", "## Outliers (modified z-score, threshold 3.5)", ""]
    notes: list[str] = []
    for name in names:
        notes.extend(anomaly.describe(anomaly.scan(conn, name)))
    lines.extend([f"- {note}" for note in notes] or ["Nothing above the threshold."])

    lines += ["", "## 14-day volume trend", ""]
    for name in names:
        series = metrics.daily_series(conn, name, days=14)
        if series:
            lines.append(
                f"- `{name}` {metrics.sparkline([n for _, n in series])}  "
                f"({series[0][0]} to {series[-1][0]})"
            )

    total = sum(metrics.sla(conn, n, price_per_tb=cfg.price_per_tb).cost_usd_30d for n in names)
    lines += [
        "",
        "## Cost",
        "",
        f"- Total recorded scan cost: **${total:.2f}** at ${cfg.price_per_tb}/TB",
        f"- Budget **${cfg.budget_usd_monthly:.2f}/month**, projected "
        f"**${spend['projected_usd']:.2f}** for {spend['month']}",
        f"- Pipelines with volume drift flagged: **{flagged}**",
        "",
        f"_Rate assumption: ${cfg.price_per_tb}/TB scanned (BigQuery on-demand style). "
        "Verify current pricing before quoting._",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render the pipeline health report.")
    parser.add_argument("--config", default=None)
    parser.add_argument("--db", default=None)
    parser.add_argument("--out", default=None)
    args = parser.parse_args(argv)

    cfg = load_config(args.config)
    db = Path(args.db) if args.db else (cfg.db if cfg.db.exists() else DEFAULT_DB)
    out = Path(args.out) if args.out else cfg.output

    conn = recorder.connect(db)
    text = render(conn, cfg, db_label=str(db))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(text)
    print(f"\nwritten to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())