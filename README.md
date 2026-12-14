# Pipeline observability — run history, SLO-style metrics, and cost per pipeline

**Problem.** A pipeline that fails silently is worse than one that fails loudly.
Most small data projects have no run history, so nobody can answer "how often does
this fail", "what is the p95 runtime", or "what does this cost per month".

**What this repo does.** Records every run into a small SQLite table, computes
success rate, p50/p95 duration, row-volume drift against a 7-day median, and cost
from bytes scanned. On top of that it tracks month-to-date spend against a budget,
compares this week with the previous one, flags outliers on duration and volume,
and exports the raw history to CSV or JSON. Renders a Markdown report you can
paste into a status update.

## Architecture

![Run history, SLA metrics, drift, cost, Markdown report](assets/architecture.svg)

```
pipeline run ─► recorder.record()  ─► runs table (sqlite)
                                        │
        ┌───────────────┬───────────────┼───────────────┬──────────────┐
        ▼               ▼               ▼               ▼              ▼
  metrics.sla()   metrics.drift()   budget.status()  compare.week()  anomaly.scan()
        └───────────────┴───────────────┴───────────────┴──────────────┘
                                        │
                                report.render()  ──► build/report.md
                                        │
                                export.write_export() ──► build/runs.csv
```

## Stack

- Python 3.11+, stdlib only (`sqlite3`, `statistics`, `datetime`, `unittest`)
- Cost model is configurable; defaults to BigQuery on-demand at **$6.25 per TB scanned**
  (verify current pricing before quoting a client)
- No external dashboard: the report is Markdown, so it lives next to the code

## Quickstart

```bash
python -m demo.seed              # 21 days of synthetic runs for 2 pipelines
python -m observe.report         # writes build/report.md
python -m observe.report --db build/observability.db --out build/status.md
python -m unittest discover -s tests -v
```

Report excerpts:

```
| pipeline | runs | success | p50 | p95 | rows (median) | cost / history | verdict |
|---|---|---|---|---|---|---|---|
| partner_feed_hourly | 63 | 98.4% | 13.0s | 21.0s | 404 | $0.38 | meets target |
| product_price_daily | 21 | 95.2% | 42.0s | 52.0s | 1,192 | $1.48 | success 95.2% below 98.0% |

**2026-12**: spent $1.14 of $50.00 (2.3%). Projection $2.53, within budget.

| pipeline | runs (prev) | success (prev) | p95 (prev) | cost (prev) |
|---|---|---|---|---|
| partner_feed_hourly | 21 (21, +0.0%) | 100.0% (95.2%, +5.0%) | 21.0s (19.0s, +10.5%) | $0.13 ($0.13, +0.0%) |
```

## Layout

| Path | Purpose |
|---|---|
| `observe/recorder.py` | schema + `record()` context manager |
| `observe/metrics.py` | success rate, p50/p95, drift vs 7-day median, ASCII sparkline |
| `observe/cost.py` | bytes to USD, 30-day projection, before/after optimisation |
| `observe/budget.py` | month-to-date spend, linear projection, per-pipeline split |
| `observe/compare.py` | 7 days against the 7 before, percentage deltas, Markdown table |
| `observe/anomaly.py` | modified z-score on duration and volume, human-readable notes |
| `observe/export.py` | run history to CSV or JSON |
| `observe/report.py` | Markdown report, sections in reading order |
| `observe/config.py` | `config/report.json` loader with unknown-key rejection |
| `demo/seed.py` | deterministic synthetic history (seeded RNG) |
| `tests/` | metrics, config, budget, comparison, anomaly, export |
| `docs/case-study.md` | what the report found on the demo data |
| `docs/pitch.md` | one-page summary for a client conversation |

## Design decisions

1. **Percentiles, not averages.** Averages hide the tail that actually pages you.
   p95 is computed with linear interpolation on the sorted duration list.
2. **Drift uses a rolling median.** Median resists a single bad day; comparing the
   latest run to the previous seven flags both drops and spikes.
3. **Cost is a first-class column.** Storing `bytes_scanned` per run makes a cost
   review a query, not an archaeology project.
4. **Report is a file.** No service to keep alive; it renders in a PR, a doc, or a
   chat message.
5. **A verdict, not just numbers.** The SLO column says "success 95.2% below
   98.0%" instead of printing two numbers and letting the reader notice. Reports
   get skimmed; the sentence survives a skim.
6. **Zero-dispersion fallback in the anomaly check.** A pipeline with identical
   runtimes has a MAD of zero, which divides every score into nothing and hides
   the one run that broke the pattern. That case falls back to relative distance
   from the median.
7. **Empty windows say so.** Week-over-week and month-to-date print `n/a` or zero
   with a note when there is no earlier data, rather than a 100% improvement over
   nothing.
8. **Thresholds in a file.** SLO targets, budget and price per TB live in
   `config/report.json`; an operator can loosen a target without touching Python.

## Limitations

- Cost model covers scanned-bytes pricing only; slot/warehouse-time pricing needs a
  second column (`compute_seconds`) and a rate table.
- Drift detection is volume-only; row-level schema drift is out of scope.
- SQLite is single-writer; for many concurrent pipelines, write to Postgres.
- Synthetic demo data is illustrative, not a benchmark.

## License

Source-available under the [PolyForm Noncommercial License 1.0.0](LICENSE.md).
You may read, run, study and modify this code for any noncommercial purpose.

**Commercial use** — deploying it inside a company's production system, shipping it
as part of paid delivery, or reselling it — requires a separate written license.
To discuss commercial licensing, open an issue here or reach the maintainer through
https://github.com/dauvex.

Required Notice: Copyright (c) 2026 Dauvex. All rights not expressly granted are reserved.
