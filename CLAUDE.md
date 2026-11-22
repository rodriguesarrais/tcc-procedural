# CLAUDE.md

Experimental environment for a TCC comparing two procedural 2D dungeon generators:
Cellular Automaton (CA) and Binary Space Partitioning (BSP). It is a research instrument,
not a game. See `README.md` for the full method.

## Commands

```bash
uv sync
uv run pytest
uv run python scripts/run_experiments.py --experiment main|sensitivity|cleanup|all [--seeds N] [--sizes 64 128]
uv run python scripts/make_figures.py [--lang en]
uv run python scripts/export_samples.py --n 4 --size 128
uv run python -m pcg.render.viewer
make            # or: uv run python scripts/run_all.py [test|experiments|analysis|paper|all]
```

## Rules that protect the validity of the experiment

- Generator code (`src/pcg/grid.py`, `src/pcg/generators/`) is pure Python: no NumPy or
  other vectorised libraries. NumPy/pandas/SciPy/matplotlib belong only to
  `experiments/report.py`.
- Fairness: both generators use the same linear `bytearray` grid and write cells one at a
  time through direct indices. Any optimisation applied to one algorithm must be applied
  to the other.
- Randomness: always a local `random.Random(seed)`; never the global `random` module.
  Same seed + same config must give an identical grid (tests enforce this).
- Timing measures `generator.generate(...)` only. BFS and metrics are never inside the
  timed interval. Keep warm-up (20 per batch) and `gc.disable()` during measurement.
- The start/end rule (`endpoints.py`) is shared by all algorithms and ignores
  connectivity. Do not change it to "farthest reachable cell".
- No recursion in BFS or flood fill (256x256 grids overflow the stack). BSP tree recursion
  is fine (depth <= `max_depth`).
- The outer border is always `WALL` after generation.
- The base CA has no post-processing; the corrected version is the separate
  `ca_cleanup` generator, whose cleanup time is part of its measured time.

## Conventions

- Code, identifiers and comments in English; short comments.
- Type hints everywhere; frozen dataclasses for configs; `generate(width, height, seed)`
  takes only size and seed.
- New generators: add to `GENERATORS` in `src/pcg/generators/__init__.py`, give the config
  class defaults for every field (needed by `config_from_id`), and add determinism,
  border and dimension tests.
- `results/raw`, `results/tables` and `results/figures` hold the data of the run reported
  in the article (2026-11-22, see `results/ENVIRONMENT.md`) and are versioned. Overwrite
  them only with a deliberate full re-run (`make experiments`), then update the article.

## Layout

- `src/pcg/grid.py`: `Grid`, `WALL = 0`, `FLOOR = 1`, `enforce_border`.
- `src/pcg/generators/`: `cellular.py`, `bsp.py`, `cleanup.py`, `base.py` (protocol, config ids).
- `src/pcg/analysis/`: `connectivity.py` (BFS, components), `metrics.py` (CSV metrics).
- `src/pcg/experiments/`: `config.py` (experiment definitions), `runner.py` (timed
  batches, CSV, `environment.json`), `report.py` (tables, tests, figures).
- `src/pcg/render/`: `png.py` (PNG export), `viewer.py` (pygame-ce viewer).
- `scripts/`: CLI entry points. `tests/`: pytest suite.

## Article

The TCC article is in `paper/` (single `main.tex`, abnTeX2, Portuguese). Read
`paper/CLAUDE.md` before editing it. Numbers in the article come from `results/`; when the
code or data change, the article must be updated to match.
