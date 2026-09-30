"""Per-map metrics. Computed after generation and never included in the timing."""

from __future__ import annotations

import math
from typing import Any

from pcg.analysis.connectivity import bfs_indices, label_components
from pcg.endpoints import find_endpoints
from pcg.grid import FLOOR, Grid

BLOCK_SIZE = 8

# Order of the metric columns in the CSV (identification columns come first).
METRIC_COLUMNS = [
    "gen_time_ms",
    "valid",
    "invalid_reason",
    "path_length",
    "path_straightness",
    "floor_ratio",
    "num_components",
    "largest_component_ratio",
    "reachable_ratio",
    "dead_ends",
    "spatial_cv",
]


def count_dead_ends(grid: Grid) -> int:
    """Floor cells with exactly one floor neighbour (4-neighbourhood)."""
    w, h, c = grid.width, grid.height, grid.cells
    last_row = (h - 1) * w
    total = 0
    for i, v in enumerate(c):
        if v != FLOOR:
            continue
        x = i % w
        n = 0
        if x > 0:
            n += c[i - 1]
        if x < w - 1:
            n += c[i + 1]
        if i >= w:
            n += c[i - w]
        if i < last_row:
            n += c[i + w]
        if n == 1:
            total += 1
    return total


def block_densities(grid: Grid, block: int = BLOCK_SIZE) -> list[float]:
    """Floor density of each ``block`` x ``block`` tile (edge tiles may be smaller)."""
    w, h, c = grid.width, grid.height, grid.cells
    out: list[float] = []
    for by in range(0, h, block):
        y_end = min(by + block, h)
        for bx in range(0, w, block):
            x_end = min(bx + block, w)
            floors = 0
            for y in range(by, y_end):
                row = y * w
                floors += sum(c[row + bx : row + x_end])
            out.append(floors / ((y_end - by) * (x_end - bx)))
    return out


def spatial_cv(grid: Grid, block: int = BLOCK_SIZE) -> float | None:
    """Coefficient of variation (population std / mean) of block floor densities.

    Low values: floor spread evenly across the map. High values: floor
    concentrated in a few regions. ``None`` when the map has no floor.
    """
    dens = block_densities(grid, block)
    mean = sum(dens) / len(dens)
    if mean == 0:
        return None
    var = sum((d - mean) ** 2 for d in dens) / len(dens)
    return math.sqrt(var) / mean


def compute_metrics(grid: Grid, gen_time_ns: int) -> dict[str, Any]:
    """All per-map metrics (see the table in README.md).

    Ratios that are undefined (e.g. no floor at all) are returned as ``None``,
    which becomes an empty CSV field.
    """
    w, h, cells = grid.width, grid.height, grid.cells
    floor_total = grid.floor_count()
    interior = grid.interior_count() or w * h

    _, sizes = label_components(cells, w, h)
    largest = max(sizes) if sizes else 0

    row: dict[str, Any] = {
        "gen_time_ms": gen_time_ns / 1e6,
        "valid": False,
        "invalid_reason": "no_floor",
        "path_length": None,
        "path_straightness": None,
        "floor_ratio": floor_total / interior,
        "num_components": len(sizes),
        "largest_component_ratio": largest / floor_total if floor_total else None,
        "reachable_ratio": None,
        "dead_ends": count_dead_ends(grid),
        "spatial_cv": spatial_cv(grid),
    }

    endpoints = find_endpoints(grid)
    if endpoints is None:
        return row
    (sx, sy), (ex, ey) = endpoints
    dist = bfs_indices(cells, w, h, sy * w + sx)
    reachable = w * h - dist.count(-1)
    row["reachable_ratio"] = reachable / floor_total
    d_end = dist[ey * w + ex]
    if d_end < 0:
        row["invalid_reason"] = "disconnected"
        return row
    row["valid"] = True
    row["invalid_reason"] = "none"
    row["path_length"] = d_end
    row["path_straightness"] = (abs(ex - sx) + abs(ey - sy)) / d_end
    return row
