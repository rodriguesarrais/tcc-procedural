# One-command pipeline. Each target calls scripts/run_all.py, which also works
# without make: uv run python scripts/run_all.py [test|experiments|analysis|paper|all]
#
#   make              test + compile and check the article (no new timings)
#   make test         pytest
#   make experiments  timed experiments + BSP profile (idle machine; overwrites results/raw)
#   make analysis     tables, figures and pair connectivity from results/raw
#   make paper        copy figures, compile with tectonic, check the article
#   make all          everything above, in order

RUN = uv run python scripts/run_all.py

.PHONY: default test experiments analysis paper all sync

default: sync
	$(RUN) test paper

sync:
	uv sync

test: sync
	$(RUN) test

experiments: sync
	$(RUN) experiments

analysis: sync
	$(RUN) analysis

paper: sync
	$(RUN) paper

all: sync
	$(RUN) all
