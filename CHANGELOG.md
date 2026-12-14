# Changelog

## 0.2.0 - 2026-12-14

Config, budget tracking, week over week comparison, anomaly flags, export, and a
test suite that covers all of it.

- **Config.** `config/report.json` drives the database path, output path, scan
  price, monthly budget and SLO targets. `observe/config.py` rejects unknown keys
  so a typo fails instead of quietly rendering the old numbers.
- **SLO verdict.** The summary table gained a verdict column: each pipeline is
  checked against a success-rate floor and a p95 ceiling, and the miss is written
  in words rather than left for the reader to infer.
- **Budget.** `observe/budget.py` sums month-to-date spend, extrapolates linearly
  to month end, splits it per pipeline and renders a table. A projection over the
  monthly budget is stated plainly.
- **Week over week.** `observe/compare.py` puts this week against the previous
  one on four metrics with percentage deltas, and prints `n/a` where the earlier
  window is empty instead of dividing by zero.
- **Anomalies.** `observe/anomaly.py` uses the modified z-score on run duration
  and volume. A steady series has a zero MAD, so that case falls back to a
  relative distance from the median rather than scoring everything as normal.
- **Export.** `observe/export.py` writes CSV or JSON from the runs table, so the
  numbers are not trapped in the Markdown renderer.
- **Report.** Rewritten around the sections above, with the trend block last.
- **Tests.** 35 tests across metrics, config, budget, comparison, anomaly and
  export, up from 3.
- **CI.** Byte-compile, tests, seed, render and export on Python 3.10 to 3.12.

## 0.1.0 - 2026-12-13

First public cut: run recorder, success rate, p50/p95, volume drift against a
7-day median, cost from bytes scanned, and a Markdown report.