"""Pair connectivity (P_par) of maps regenerated from experiment CSV rows.

Maps are regenerated from ``algorithm``/``config_id``/size/seed, which gives the
same grid as in the experiment because generation is deterministic. Nothing
here is timed. The CSV's ``num_components`` is checked against the regenerated
map, so a mismatch (different code or seeds) stops the run.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator
from typing import Any

from pcg.analysis.connectivity import label_components, pair_connectivity
from pcg.generators import Generator, generator_from_id

PAIR_COLUMNS = ["algorithm", "width", "height", "seed", "config_id", "floor_cells", "num_components", "p_pair"]


def pair_connectivity_rows(
    rows: Iterable[dict[str, Any]],
    log: Callable[[str], None] | None = None,
) -> Iterator[dict[str, Any]]:
    """Yield one P_par row per input row (keys as in the experiment CSV)."""
    cache: dict[tuple[str, str], Generator] = {}
    for i, row in enumerate(rows):
        algo, cid = str(row["algorithm"]), str(row["config_id"])
        width, height, seed = int(row["width"]), int(row["height"]), int(row["seed"])
        gen = cache.get((algo, cid))
        if gen is None:
            gen = cache[(algo, cid)] = generator_from_id(algo, cid)
        grid = gen.generate(width, height, seed)
        _, sizes = label_components(grid.cells, width, height)
        expected = row.get("num_components")
        if expected is not None and str(expected) != "" and int(expected) != len(sizes):
            raise ValueError(
                f"{algo} {width}x{height} seed {seed}: {len(sizes)} components, CSV says {expected}"
            )
        if log and i % 1000 == 0:
            log(f"  {algo} {width}x{height} seed {seed}")
        yield {
            "algorithm": algo,
            "width": width,
            "height": height,
            "seed": seed,
            "config_id": cid,
            "floor_cells": sum(sizes),
            "num_components": len(sizes),
            "p_pair": pair_connectivity(sizes),
        }
