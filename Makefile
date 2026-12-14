PY ?= python

.PHONY: help seed report export test lint clean

help:
	@echo "make seed    - build a synthetic run history in build/observability.db"
	@echo "make report  - render build/report.md from that history"
	@echo "make export  - write build/runs.csv"
	@echo "make test    - run the unittest suite"
	@echo "make lint    - byte-compile and run ruff if installed"
	@echo "make clean   - delete the build directory"

seed:
	$(PY) -m demo.seed

report:
	$(PY) -m observe.report

export:
	$(PY) -c "import observe.recorder as r, observe.export as e; c=r.connect('build/observability.db'); print(e.write_export(c,'build/runs.csv'), 'rows')"

test:
	$(PY) -m unittest discover -s tests -v

lint:
	$(PY) -m compileall -q observe demo
	-$(PY) -m ruff check observe demo tests

clean:
	rm -rf build
	find . -name __pycache__ -type d -exec rm -rf {} +