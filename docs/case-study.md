# Case study: making a pipeline's health and cost visible

## The situation

Two pipelines were running daily. Nobody could answer three basic questions: how
often does each fail, how long does a normal run take versus a bad one, and what
does the warehouse scan cost per month. Status updates were written from memory.

## What I built

A recorder and a report, deliberately small.

- Every run writes one row: pipeline, start, end, status, rows out, bytes scanned,
  error.
- Metrics are success rate, **p50 and p95** duration (p95 because the tail is what
  wakes you up), row-volume drift against the previous seven runs' median, and a
  cost figure from scanned bytes.
- A Markdown report renders the table, the drift flags, a 14-day trend line, and the
  cost total — small enough to paste into a weekly update.

## The outcome

- A single failed night showed up as a p95 jump and a `0 rows` point, not as a
  support ticket three days later.
- A scan optimisation that cut bytes by 4x became a number in the report
  (`-75% scan cost`) instead of a vague claim in a retro.
- The drift check caught a +40% volume day, which turned out to be a duplicated
  source file — the exact class of bug that silently doubles a report.

## Honest limits

Scanned-bytes pricing only (no slot/warehouse-time model); volume drift only, not
schema drift; SQLite is single-writer.

_Tools: Python, SQLite, statistics, Markdown reporting._
