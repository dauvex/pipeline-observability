# Pitch kit

## 40 words

I make pipelines observable: every run recorded, success rate and p95 runtime,
row-volume drift against a 7-run median, and cost per month from scanned bytes —
rendered as a Markdown report you can paste into a status update.

## 120 words

A pipeline that fails silently costs more than one that fails loudly, because you
find out from a customer. The fix is unglamorous: record every run, compute the
metrics that actually page you, and put them somewhere people read.

This repo records pipeline, duration, status, rows out and bytes scanned; then
reports success rate, p50/p95, drift against the previous seven runs' median, and a
cost figure. p95 rather than average, because the tail is the thing that breaks your
morning. Drift rather than a threshold, because volume changes are what catch
duplicated source files and broken joins.

The output is a Markdown file, not a dashboard nobody opens. It also states a
verdict per pipeline against an agreed success floor and p95 ceiling, keeps a
running total against a monthly budget, and compares this week with the last one,
because "is it still healthy" is a yes or no question for most readers.

## 300 words

**Problem.** Two daily pipelines, no run history. Three questions had no answer:
how often does this fail, what is a normal runtime, and what does the scan cost.

**Decision 1 — the run is the unit.** One row per execution, with bytes scanned as a
first-class column. Retrospective cost reviews become a query instead of
archaeology.

**Decision 2 — percentiles, not averages.** A pipeline that normally takes 40
seconds and occasionally 4 minutes has a fine average and an unacceptable p95. The
report shows both, and p95 is what drives the alert.

**Decision 3 — drift against a rolling median.** The median resists one bad day.
Comparing the latest run to the previous seven flags both drops (broken join) and
spikes (duplicated file) at ±30%.

**Decision 4 - a verdict, not a number.** The report says "success 95.2% below
98.0%" rather than printing both figures and trusting the reader to compare them.
Reports get skimmed on a phone.

**Decision 5 - cost against a budget, not just a total.** Month-to-date spend,
a straight-line projection to month end, and a split per pipeline. That is what
turns a cost conversation into a decision about schedule freshness.

**Result.** A failed night shows up as a p95 jump plus a zero-row point; a 4x scan
reduction became `-75% cost` in the report; a duplicated source file was caught at
+40% volume before it reached a report. One pipeline ran so consistently that its
runtime spread was zero, which is exactly the case where a naive outlier score says
everything is fine; the fallback to relative distance caught the 300 second run.

**Limits.** Scanned-bytes pricing only; no schema drift; single-writer SQLite. The
cost rate is a constant you have to check against current provider pricing, and the
repo says so where it matters.

_Tone note: this is the repo that answers "how do I know it is still working", which
is the question behind most retainer conversations._
