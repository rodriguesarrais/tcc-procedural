# Procedural 2D Dungeon Generation: Cellular Automata vs. Binary Space Partitioning

Reproducible experimental environment for an undergraduate thesis (TCC) comparing two
procedural generators of 2D tile-grid dungeons:

- **Cellular Automaton (CA)**: organic, cave-like maps.
- **Binary Space Partitioning (BSP)**: rooms connected by corridors.

The software generates thousands of maps with controlled seeds and measures, per map,
the generation time, the validity (start and end connected, checked with BFS) and the
distribution of usable space. Results are exported as CSV files, statistical tables,
article-ready figures (PNG, 300 dpi) and visual samples. It is a research instrument,
not a game.

## Research questions

1. Which algorithm generates maps faster, and how does time grow with grid size?
2. What is the rate of valid maps of each algorithm without post-processing?
3. How does each algorithm distribute usable space (amount, fragmentation and
   position of floor cells on the grid)?

## Setup

Requirements: Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync          # creates .venv and installs all dependencies
uv run pytest    # runs the test suite
```

Without uv: `python -m venv .venv`, activate it, then `pip install -e . pytest`.

## Reproducing the experiments

### One command

`scripts/run_all.py` runs the pipeline in order; the `Makefile` wraps it (use
`uv run python scripts/run_all.py <steps>` where `make` is not installed).

| Command | What it does |
|---|---|
| `make` | `uv sync`, tests, then compiles and checks the article (no new timings) |
| `make test` | pytest |
| `make experiments` | timed experiments (main, sensitivity, cleanup), BSP profile and a timing stability check. Overwrites `results/raw`; run on an idle machine |
| `make analysis` | tables, figures and pair connectivity from `results/raw` (pair connectivity is slow) |
| `make paper` | copies figures to `paper/imagens`, compiles with tectonic (skipped if not installed), checks that no `\pendente` is left, resumo/abstract have at most 250 words and there are no undefined references |
| `make all` | all of the above, in order |

The stability check compares the same maps (CA and BSP, 128x128, seeds 0-499, default
configs) in the main and sensitivity experiments and flags a difference above 2% between
their median times.

### Individual steps

Every step is a single command. Outputs go to `results/`. The files of the run reported
in the article are versioned; `results/ENVIRONMENT.md` catalogues the machine and
software of that run. Re-running overwrites them.

| Step | Command | Output |
|---|---|---|
| Main experiment (2 algorithms x 3 sizes x 1,000 seeds) | `uv run python scripts/run_experiments.py --experiment main` | `results/raw/main.csv` |
| Sensitivity experiment (18 configs x 500 seeds at 128x128) | `uv run python scripts/run_experiments.py --experiment sensitivity` | `results/raw/sensitivity.csv` |
| CA + cleanup experiment (optional) | `uv run python scripts/run_experiments.py --experiment cleanup` | `results/raw/cleanup.csv` |
| All three experiments | `uv run python scripts/run_experiments.py --experiment all` | all of the above |
| Tables and figures | `uv run python scripts/make_figures.py` | `results/tables/`, `results/figures/` |
| Sample maps | `uv run python scripts/export_samples.py --n 4 --size 128` | `results/samples/` |
| Interactive viewer | `uv run python -m pcg.render.viewer` | window |

Each run also writes `results/raw/environment.json` (Python version, OS, CPU, RAM, date,
git commit and the experiment parameters), keyed by experiment name.

Useful options:

- `run_experiments.py --seeds 10 --sizes 64 128` runs a quick subset (seeds 0-9).
  `--seed-start`, `--warmup` and `--out-dir` are also available; sizes accept `128` or `160x90`.
- `make_figures.py --lang en` switches figure labels to English (default: Portuguese).
  `--density-seeds 200` speeds up figure 5 during drafts.
- `export_samples.py --components` also saves a PNG colouring each connected component.

Reference run times on a 2.1 GHz Xeon (CPython 3.12): main experiment ~5 min,
sensitivity ~4 min, cleanup ~5 min, figures ~1 min.

**Timing protocol.** Run the experiments on an otherwise idle machine and keep the
`environment.json` with the results. Absolute times depend on the hardware; the
comparison between algorithms within one run is what the analysis relies on.

## Project layout

```
src/pcg/
  grid.py                  Grid model (WALL = 0, FLOOR = 1, linear bytearray)
  endpoints.py             Start/end placement rule
  generators/
    base.py                Generator protocol, config ids
    cellular.py            Cellular Automaton ("ca")
    bsp.py                 Binary Space Partitioning ("bsp")
    cleanup.py             CA + largest-component cleanup ("ca_cleanup")
  analysis/
    connectivity.py        Iterative BFS, shortest path, connected components
    metrics.py             Per-map metrics
  render/
    png.py                 PNG export with start/end/path/component overlays
    viewer.py              Interactive pygame-ce viewer
  experiments/
    config.py              Experiment definitions (main, sensitivity, cleanup)
    runner.py              Timed batches, CSV and environment metadata
    report.py              Statistics, tables and figures
scripts/                   Command-line entry points
tests/                     pytest suite
results/                   Generated outputs (raw/, tables/, figures/, samples/)
```

## Method

### Grid

A `Grid` is a single `bytearray` of `width x height` cells indexed by `y * width + x`,
with `WALL = 0` and `FLOOR = 1`. Both generators use this structure and write cells one
at a time through direct indices, so neither algorithm receives a storage or
vectorisation advantage. The outer border is always `WALL` at the end of generation.
The generator code is pure Python; NumPy and pandas appear only in the analysis layer.

Every generator takes its parameters in a frozen dataclass and exposes
`generate(width, height, seed) -> Grid`, drawing numbers only from a local
`random.Random(seed)`. The same seed and config always produce the same grid.

### Cellular Automaton (`ca`)

| Parameter | Default | Meaning |
|---|---|---|
| `fill_prob` | 0.45 | Initial probability of a cell being wall |
| `iterations` | 5 | Number of smoothing steps |
| `wall_threshold` | 5 | A cell becomes wall if its 3x3 neighbourhood (itself included) holds at least this many walls |

1. Interior cells are wall with probability `fill_prob`, otherwise floor. Border cells
   start as wall and draw no random numbers.
2. `iterations` smoothing steps with a double buffer. Cells outside the grid count as
   walls. Border cells are computed by the same rule (with bounds checks); the border is
   forced to wall only at the end, as specified.
3. The border is forced to wall.

No post-processing is applied: fragmentation into disconnected caves is one of the
measured behaviours.

### Binary Space Partitioning (`bsp`)

| Parameter | Default | Meaning |
|---|---|---|
| `min_leaf_size` | 10 | Smallest width/height of a leaf |
| `max_depth` | 6 | Maximum tree depth |
| `split_ratio_range` | (0.4, 0.6) | Range of the relative cut position |
| `room_margin` | 1 | Minimum gap between a room and its leaf edges |
| `min_room_size` | 4 | Smallest room side |
| `corridor_width` | 1 | Corridor width |

1. The root is the grid minus its 1-cell border.
2. A node becomes a leaf at `max_depth` or when no orientation can be cut without a child
   smaller than `min_leaf_size`. Orientation: vertical if width/height > 1.25,
   horizontal if height/width > 1.25, otherwise random; if the drawn orientation is not
   feasible the other one is used. The cut position is drawn uniformly from
   `split_ratio_range` and clamped so that both children keep at least `min_leaf_size`.
3. Each leaf receives one room with uniformly drawn size (at least `min_room_size`) and
   position, respecting `room_margin`.
4. Bottom-up connection: for every internal node, the centre of a random room of the left
   subtree is joined to the centre of a random room of the right subtree by an L-shaped
   corridor (horizontal-first or vertical-first, drawn at random).
5. The border is forced to wall.

By induction every subtree is connected, so every BSP map is connected by construction.
A validity rate of 100% is therefore expected; it is a finding to discuss (structural
guarantee vs. organic appearance), not a flaw of the experiment.

### CA + cleanup (`ca_cleanup`, optional variant)

The standard CA followed by keeping only the largest 4-connected floor region (ties go to
the region found first in row-major order). The cleanup is part of the algorithm, so its
cost is included in the measured time. This quantifies the cost of the correction
against the validity it buys.

### Start and end placement

The rule is identical for all generators and deliberately ignores connectivity (choosing
"the farthest reachable cell" would make every map valid by construction):

- **Start**: the floor cell closest (Euclidean distance) to the top-left corner.
- **End**: the floor cell closest to the bottom-right corner, excluding the start cell.
- Ties: smaller `y`, then smaller `x`.
- A map with fewer than two floor cells is invalid (`no_floor`).

### Metrics (one CSV row per map)

| Column | Meaning |
|---|---|
| `algorithm`, `width`, `height`, `seed`, `config_id` | Identification (`config_id` lists every parameter, e.g. `fill_prob=0.45;iterations=5;wall_threshold=5`) |
| `gen_time_ms` | Time of `generate(...)` only (no BFS, no metrics) |
| `valid` | Start and end exist and are connected |
| `invalid_reason` | `none`, `no_floor` or `disconnected` |
| `path_length` | BFS distance from start to end (empty if invalid) |
| `path_straightness` | Manhattan distance start-end / `path_length` |
| `floor_ratio` | Floor cells / interior (non-border) cells |
| `num_components` | Number of disconnected floor regions (4-neighbourhood) |
| `largest_component_ratio` | Largest region / total floor |
| `reachable_ratio` | Floor reachable from the start / total floor |
| `dead_ends` | Floor cells with exactly one floor neighbour (4-neighbourhood) |
| `spatial_cv` | Coefficient of variation (population std / mean) of floor density over 8x8 blocks of the full grid; low = floor spread evenly, high = floor concentrated |

Ratios that are undefined (for example, no floor at all) are left empty. Together,
`floor_ratio`, `largest_component_ratio`, `reachable_ratio` and `spatial_cv` describe
the distribution of usable space. BFS and component labelling are iterative
(`collections.deque` and explicit stacks), so 256x256 grids cannot overflow the stack.

### Timing protocol

- `time.perf_counter_ns()` wraps `generator.generate(...)` and nothing else.
- 20 warm-up generations (discarded, seeds offset by 10^9) before each batch.
- The garbage collector is disabled during each measurement (`gc.disable()` /
  `gc.enable()` in `try/finally`) and a full collection runs before each batch.
- Batches are ordered size-first, so all algorithms of one size run close together in time.
- Every algorithm uses the same seeds (0-999 in the main experiment) at every size.

### Experiments

- **Main**: `ca` and `bsp` (default configs) at 64x64, 128x128 and 256x256, seeds 0-999
  (6,000 maps).
- **Sensitivity**: 128x128, seeds 0-499. CA: `fill_prob` in {0.40, 0.45, 0.50} x
  `iterations` in {3, 5, 7}. BSP: `min_leaf_size` in {6, 10, 16} x `max_depth` in {4, 6, 8}.
- **Cleanup** (optional): `ca_cleanup` at the main sizes and seeds.

### Statistical analysis (`scripts/make_figures.py`)

Tables are written to `results/tables/` as CSV, Markdown and LaTeX:

- `summary`: per algorithm and size, mean, standard deviation, median, quartiles, IQR and
  Student-t 95% CI of the mean for `gen_time_ms`, `floor_ratio`,
  `largest_component_ratio`, `spatial_cv` and `path_length` (valid maps only).
- `validity`: valid-map rate per algorithm and size with the Wilson 95% interval and the
  count of each invalid reason.
- `tests_mann_whitney`: two-sided Mann-Whitney U for every metric, size and pair of
  algorithms, with Cliff's delta (magnitude thresholds of Romano et al., 2006:
  negligible < 0.147 <= small < 0.33 <= medium < 0.474 <= large) and Holm-adjusted p-values.
  The maps of different algorithms are generated independently, so the samples are
  treated as independent even though they share seeds.
- `tests_fisher_validity`: Fisher's exact test on the valid/invalid 2x2 table of each pair.
- `sensitivity`: validity (Wilson CI), mean floor ratio, components, spatial CV and time
  per parameter combination.

With 1,000 maps per group almost every difference is statistically significant; report
the effect sizes (Cliff's delta) alongside the p-values.

### Figures (`results/figures/`, 300 dpi, white background)

1. `fig1_gen_time_boxplot.png`: generation time per algorithm, grouped by size (log scale).
2. `fig2_time_scaling.png`: mean time vs. number of cells (log-log) with 95% CIs and the
   fitted log-log slope (about 1 means linear growth).
3. `fig3_validity.png`: validity rate per algorithm and size with Wilson error bars.
4. `fig4_floor_ratio_hist.png`: overlaid `floor_ratio` histograms per size.
5. `fig5_density_heatmap.png`: per-position floor frequency over the 1,000 maps of
   128x128 of each algorithm (regenerated from the seeds), showing spatial bias.
6. `fig6_sensitivity.png`: validity and mean `floor_ratio` per parameter combination.
7. `fig7_samples.png`: four maps per algorithm with start, end and BFS path.

Algorithm colours are fixed per algorithm across all figures (CA blue, BSP orange,
CA + cleanup green) and were checked for colour-vision-deficiency separation.

## Interactive viewer

`uv run python -m pcg.render.viewer [--size 128] [--seed 0] [--tile 5]`

| Key | Action |
|---|---|
| `1` / `2` / `3` | CA / BSP / CA + cleanup |
| `Space` / `Backspace` | Next / previous seed |
| `P` | Show or hide the BFS path |
| `C` | Colour connected components |
| `S` | Save the current map as PNG in `results/samples/` |
| `Esc` / `Q` | Quit |

The header shows the algorithm, seed, generation time, number of components and validity.

## Tests

`uv run pytest` covers determinism, border and dimensions for every generator, a
hand-computed CA iteration on a 5x5 grid, BSP connectivity over 200 seeds and its tree
invariants, BFS and components on hand-written grids, the endpoint tie-break rule, the
metrics on hand-made grids, the runner CSV format, the statistical helpers and an
end-to-end report build.
