# Execution environment of the reported run

The article (`paper/main.tex`) reports the run of **2026-11-22, 15:39–15:55 UTC**
(12:39–12:55 local time, UTC−3). All files in `results/raw`, `results/tables` and
`results/figures` come from that run. Values below were read from the machine with
`Get-CimInstance`/`powercfg` (Windows), `environment.json` and the tool version commands;
nothing is estimated.

## Hardware

| Item | Value |
|---|---|
| CPU | Intel Core i5-11400F (11th gen, "Intel64 Family 6 Model 167 Stepping 1") |
| Cores / threads | 6 physical cores, 12 logical processors |
| Base clock (reported) | 2.60 GHz (`MaxClockSpeed` 2592 MHz) |
| Cache | L2 3 MiB, L3 12 MiB |
| Memory | 32 GB DDR4 (4 × 8 GB), configured at 3200 MT/s; 31.86 GiB visible to the OS |
| GPU | NVIDIA GeForce RTX 3060 (not used: generation and analysis run on the CPU) |
| Form factor | Desktop, mains power |

## Operating system and power

| Item | Value |
|---|---|
| OS | Microsoft Windows 11 Pro, version 25H2, build 10.0.26200, 64-bit |
| Power plan | "Alto desempenho" (High performance), GUID `8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c` |
| Load before the run | 0.2–3.8% total CPU (eight 1-s samples, 12:38 local) |
| Use during the run | no interactive use; desktop applications open but idle; nothing else launched |
| Sleep | idle sleep blocked for the session (keep-awake) |

## Software

| Item | Version |
|---|---|
| Python | CPython 3.12.13 (main, Apr 14 2026) [MSC v.1944 64 bit (AMD64)] |
| Timer | `time.perf_counter_ns` → `QueryPerformanceCounter()`, resolution 100 ns |
| Environment manager | uv 0.11.21; dependencies pinned in `uv.lock` |
| Analysis libraries | numpy 2.5.3, pandas 3.0.6, scipy 1.18.1, matplotlib 3.11.2, pillow 12.3.0 |
| Tests | pytest 9.1.1 |
| Generator code | commit `a53a552` (`src/pcg/grid.py`, `src/pcg/generators/` unchanged since) |
| LaTeX (local preview) | Tectonic 0.17.0; the final PDF is built on Overleaf |
| Git | 2.54.0.windows.1 |

Generator code is pure Python (standard library only); NumPy/pandas/SciPy/matplotlib are
used only by the analysis layer, after generation and outside the timed interval.

## Timeline (UTC, from `environment.json` and `profile_bsp_environment.json`)

| Start | Step | Command |
|---|---|---|
| 15:39:49 | main experiment (6,000 maps) | `run_experiments.py --experiment all` |
| 15:44:55 | sensitivity experiment (9,000 maps) | (same command) |
| 15:49:19 | CA with cleanup (3,000 maps) | (same command) |
| 15:54:28 | BSP profile (3,000 seeds × 2 timed generations) | `profile_bsp.py` |

Run sequentially in one shell, one process at a time, single thread. Protocol: 20 warm-up
generations per batch, `gc.collect()` before each batch, GC disabled during each timed
call, BFS and metrics outside the timed interval (see `src/pcg/experiments/runner.py`).

Analysis afterwards (not timed): `make_figures.py` (tables, figures) and
`pair_connectivity.py`. Pair connectivity depends only on the maps, which are
deterministic from the seeds; its values are the same for any run with the same code.

## Stability of the reported run

The same maps appear in two experiments (CA and BSP default configs, 128×128, seeds
0–499). Median generation time, main vs. sensitivity:

| Algorithm | Main | Sensitivity | Ratio |
|---|---|---|---|
| CA | 32.76 ms | 32.80 ms | 1.001 |
| BSP | 0.827 ms | 0.821 ms | 0.993 |

Coefficient of variation of generation time per group: 3–15% (largest relative values in
the shortest groups). In every group the interquartile range is below the standard
deviation and the median below the mean, i.e. dispersion comes from a few slow outliers.
The BSP profile totals (0.24, 0.85, 1.57 ms) are within 3% of the main-experiment means.

## Discarded run (`results/archive/run_2026-11-22_noisy/`)

A run earlier the same day (13:53–14:13 UTC) overlapped other activity on the machine,
including test suites started during it. The median time of the same maps was 23%
higher in the sensitivity experiment than in the main one (CA 128×128, seeds 0–499:
48.4 vs 39.4 ms), so it was discarded.
It is kept only as evidence for that statement in the article ("Ambiente experimental").
An even earlier run (13:31–13:50 UTC) was overwritten by it and is not available.

## Reproducing

```
uv sync
make experiments   # or: uv run python scripts/run_all.py experiments  (idle machine)
make analysis
make paper
```

Absolute times depend on the machine; a new run on other hardware replaces every timing
number in the article (see `paper/CLAUDE.md`). Validity, space metrics and P_par do not
depend on the machine.
