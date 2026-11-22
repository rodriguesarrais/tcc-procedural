"""Auxiliary BSP profile: carving time vs. the other steps, and carving counts.

Not part of the main timing protocol. For each seed the BSP map is generated
twice with the same timing wrapper as the runner (``perf_counter_ns`` around
``generate`` only, GC disabled):

* ``total``: the unmodified generator;
* ``no_carve``: the same generator while ``pcg.generators.bsp._carve`` is
  temporarily replaced by a function that writes nothing.

Carving draws no random numbers, so the tree, rooms and corridor pairs are the
same in both runs; ``carve = total - no_carve`` is the time spent writing
floor cells. The cost of calling ``_carve`` stays in ``no_carve``. The
generator source is not changed; the original function is restored after use.

A separate untimed pass counts what carving writes: calls, cells written
(overlaps counted again) and rectangle rows carved. Floor cells are counted on
the final grid.
"""

from __future__ import annotations

import gc
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from typing import Any

from pcg.experiments.runner import WARMUP_SEED_OFFSET, time_generation
from pcg.generators import bsp as bsp_module
from pcg.generators.bsp import BSPConfig, BSPGenerator
from pcg.grid import FLOOR

PROFILE_COLUMNS = [
    "width", "height", "seed", "total_ns", "no_carve_ns",
    "carve_calls", "cells_written", "rows_carved", "floor_cells",
]


def _no_carve(cells: bytearray, width: int, height: int, x0: int, y0: int, x1: int, y1: int) -> None:
    return None


class CarveCounter:
    """Replacement for ``_carve`` that carves like the original and counts."""

    def __init__(self, original: Callable[..., None]) -> None:
        self.original = original
        self.calls = 0
        self.cells = 0
        self.rows = 0

    def __call__(self, cells: bytearray, width: int, height: int, x0: int, y0: int, x1: int, y1: int) -> None:
        self.calls += 1
        cx0, cy0 = max(x0, 1), max(y0, 1)
        cx1, cy1 = min(x1, width - 2), min(y1, height - 2)
        if cx0 <= cx1 and cy0 <= cy1:
            self.rows += cy1 - cy0 + 1
            self.cells += (cx1 - cx0 + 1) * (cy1 - cy0 + 1)
        self.original(cells, width, height, x0, y0, x1, y1)


@contextmanager
def patched_carve(replacement: Callable[..., None]) -> Iterator[None]:
    """Temporarily replace ``bsp._carve``; the original is always restored."""
    original = bsp_module._carve
    bsp_module._carve = replacement
    try:
        yield
    finally:
        bsp_module._carve = original


def count_carving(gen: BSPGenerator, width: int, height: int, seed: int) -> tuple[int, int, int, int]:
    """Untimed: (carve calls, cells written, rows carved, floor cells of the final grid)."""
    counter = CarveCounter(bsp_module._carve)
    with patched_carve(counter):
        grid = gen.generate(width, height, seed)
    if grid.cells != gen.generate(width, height, seed).cells:
        raise AssertionError("counting pass changed the map")
    floor = sum(1 for c in grid.cells if c == FLOOR)
    return counter.calls, counter.cells, counter.rows, floor


def profile_size(
    width: int,
    height: int,
    seeds: Iterable[int],
    config: BSPConfig | None = None,
    warmup: int = 20,
) -> Iterator[dict[str, Any]]:
    """Yield one profile row per seed at one grid size."""
    gen = BSPGenerator(config)
    seeds = list(seeds)
    counts = {seed: count_carving(gen, width, height, seed) for seed in seeds}

    for i in range(warmup):
        gen.generate(width, height, WARMUP_SEED_OFFSET + i)
        with patched_carve(_no_carve):
            gen.generate(width, height, WARMUP_SEED_OFFSET + i)
    gc.collect()
    for seed in seeds:
        _, total_ns = time_generation(gen, width, height, seed)
        with patched_carve(_no_carve):
            _, no_carve_ns = time_generation(gen, width, height, seed)
        calls, cells, rows, floor = counts[seed]
        yield {
            "width": width,
            "height": height,
            "seed": seed,
            "total_ns": total_ns,
            "no_carve_ns": no_carve_ns,
            "carve_calls": calls,
            "cells_written": cells,
            "rows_carved": rows,
            "floor_cells": floor,
        }
