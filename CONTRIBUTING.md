# Working on this repo

Standard library only, so setup is two commands:

```bash
git clone https://github.com/dauvex/pipeline-observability
cd pipeline-observability
python -m demo.seed          # writes build/observability.db
python -m observe.report     # writes build/report.md
python -m unittest discover -s tests -v
```

Python 3.10 or newer. Nothing to install.

## The loop

| You changed | Run |
|---|---|
| `observe/metrics.py`, `observe/cost.py` | `python -m unittest discover -s tests -v` |
| `observe/report.py` | `python -m demo.seed` then `python -m observe.report`, read the Markdown |
| `config/report.json` | `python -m observe.report` and check the budget and SLO lines moved |
| `demo/seed.py` | `python -m demo.seed`, then re-render; the RNG is seeded, so numbers stay reproducible |

`make seed`, `make report`, `make test` are the same commands with less typing.

## Adding a metric

1. Put the arithmetic in `metrics.py` as a pure function over a list of values
   where you can. Percentiles, medians and drift already have examples.
2. Add the column to the SLO table in `report.render()`. Update the header row,
   the separator row and every `lines.append` together, or the table breaks.
3. Add a test in `tests/test_metrics.py` with numbers small enough to check by
   hand. Do not assert on a rendered string unless the format is the contract.
4. If the metric needs a new threshold, put it in `config/report.json` and in
   `observe/config.py` with a default that keeps the demo green.

## Adding a report section

Sections are plain string building, in reading order. Keep the rule that a
section works with an empty database: `demo.seed` starts from scratch, and a
fresh clone runs the report before any real data exists.

Anything that raises on empty input (`statistics.median([])` for example) needs
a guard that returns a sentence instead of a number.

## Style

- Types on public functions. Docstrings explain why the function exists, not what
  the signature already says.
- `unittest`, not `pytest`, so the suite runs on a machine with no packages.
- No dashboard, no service. If a change needs something long-running to be
  useful, it is probably out of scope for this repo.
- SQL lives in the module that owns the table, not in the renderer.

## Commits

One logical change per commit, imperative subject. If a threshold or a rate
assumption changes, say which one and why in the body: the cost numbers in this
repo are quoted at people.