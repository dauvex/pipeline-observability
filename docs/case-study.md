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
  cost total, small enough to paste into a weekly update.
- A second pass added what people asked for after reading the first report: a
  verdict per pipeline against an agreed success floor and p95 ceiling, month-to-date
  spend against a monthly budget with a linear projection, this week against the week
  before on four metrics, and a modified z-score to flag the runs that sit outside the
  normal spread on duration or volume.
- The raw history exports to CSV or JSON, so a question the report does not answer
  can be asked in a spreadsheet instead of a code change.

## The outcome

- A single failed night showed up as a p95 jump and a `0 rows` point, not as a
  support ticket three days later.
- A scan optimisation that cut bytes by 4x became a number in the report
  (`-75% scan cost`) instead of a vague claim in a retro.
- The drift check caught a +40% volume day, which turned out to be a duplicated
  source file, the exact class of bug that silently doubles a report.
- The budget line settled an argument about whether a schedule change was worth it:
  the projection moved from $2.53 to $9.80 a month, small enough to decide on
  freshness rather than cost.
- One pipeline had a runtime so consistent that the spread was zero. The anomaly
  check originally scored every run as normal because of it; the fallback to
  relative distance from the median is why the one 300 second run was caught.

## Honest limits

Scanned-bytes pricing only (no slot/warehouse-time model); volume drift only, not
schema drift; SQLite is single-writer. The budget projection is a straight line from
month-to-date spend, so a mid-month schedule change makes it optimistic or
pessimistic until the next full month.

_Tools: Python, SQLite, statistics, Markdown reporting._
