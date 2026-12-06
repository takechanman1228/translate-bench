PYTHON ?= python3
RUFF ?= ruff
export PYTHONDONTWRITEBYTECODE := 1
# One BLAS thread keeps the bootstrap's floating-point sums identical across machines.
export OPENBLAS_NUM_THREADS := 1
export VECLIB_MAXIMUM_THREADS := 1

.PHONY: check verify test lint public-tree generated overall site figures

check: lint test public-tree verify generated

lint:
	$(RUFF) check --no-cache translate_bench tests tools

test:
	$(PYTHON) -m unittest discover -s tests -t .

public-tree:
	$(PYTHON) tools/check_public_tree.py --history

verify:
	$(PYTHON) -m translate_bench.cli verify

generated:
	$(PYTHON) -m translate_bench.overall --check
	$(PYTHON) -m translate_bench.export.site_data --check

# Run before `make site`: the site carries the Overall score.
overall:
	$(PYTHON) -m translate_bench.overall

site:
	$(PYTHON) -m translate_bench.export.site_data

# Needs the figures extra: python -m pip install -e '.[figures]'
figures:
	$(PYTHON) -m translate_bench.export.figures
