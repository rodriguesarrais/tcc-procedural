"""Cellular Automaton (cave-style) dungeon generator.

1. Each interior cell starts as ``WALL`` with probability ``fill_prob``,
   otherwise ``FLOOR``; the border starts as ``WALL``.
2. ``iterations`` smoothing steps with a double buffer: a cell becomes
   ``WALL`` when its 3x3 Moore neighbourhood (itself included) holds at least
   ``wall_threshold`` walls. Cells outside the grid count as walls.
3. The border is forced to ``WALL``.

No post-processing: fragmentation into disconnected caves is one of the
behaviours under measurement (see ``ca_cleanup`` for the corrected variant).
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from pcg.grid import FLOOR, WALL, Grid, enforce_border


@dataclass(frozen=True)
class CellularConfig:
    fill_prob: float = 0.45
    iterations: int = 5
    wall_threshold: int = 5

    def __post_init__(self) -> None:
        if not 0.0 <= self.fill_prob <= 1.0:
            raise ValueError("fill_prob must be in [0, 1]")
        if self.iterations < 0:
            raise ValueError("iterations must be >= 0")
        if not 0 <= self.wall_threshold <= 10:
            raise ValueError("wall_threshold must be in [0, 10]")


def initial_fill(width: int, height: int, fill_prob: float, rng: random.Random) -> bytearray:
    """Random initial state; border cells stay ``WALL`` and draw no numbers."""
    cells = bytearray(width * height)  # all WALL
    rand = rng.random
    for y in range(1, height - 1):
        row = y * width
        for x in range(1, width - 1):
            cells[row + x] = WALL if rand() < fill_prob else FLOOR
    return cells


def _floor_count_checked(src: bytearray, width: int, height: int, x: int, y: int) -> int:
    """Floor cells in the 3x3 block around (x, y); out-of-bounds cells add nothing."""
    total = 0
    for ny in (y - 1, y, y + 1):
        if 0 <= ny < height:
            row = ny * width
            for nx in (x - 1, x, x + 1):
                if 0 <= nx < width:
                    total += src[row + nx]
    return total


def step(src: bytearray, dst: bytearray, width: int, height: int, wall_threshold: int) -> None:
    """One smoothing step, reading ``src`` and writing every cell of ``dst``.

    Since ``WALL == 0`` and ``FLOOR == 1``, the 3x3 sum counts floor cells and
    ``walls = 9 - floors``; out-of-bounds cells therefore count as walls.
    """
    max_floors_for_wall = 9 - wall_threshold  # WALL iff 9 - floors >= threshold
    # Interior cells: all nine neighbours are in bounds, no checks needed.
    for y in range(1, height - 1):
        row = y * width
        up = row - width
        down = row + width
        for x in range(1, width - 1):
            floors = (
                src[up + x - 1] + src[up + x] + src[up + x + 1]
                + src[row + x - 1] + src[row + x] + src[row + x + 1]
                + src[down + x - 1] + src[down + x] + src[down + x + 1]
            )
            dst[row + x] = WALL if floors <= max_floors_for_wall else FLOOR
    # Border cells: bounds-checked neighbourhood.
    border = [(x, 0) for x in range(width)]
    if height > 1:
        border += [(x, height - 1) for x in range(width)]
    for y in range(1, height - 1):
        border.append((0, y))
        if width > 1:
            border.append((width - 1, y))
    for x, y in border:
        floors = _floor_count_checked(src, width, height, x, y)
        dst[y * width + x] = WALL if floors <= max_floors_for_wall else FLOOR


class CellularAutomaton:
    name = "ca"

    def __init__(self, config: CellularConfig | None = None) -> None:
        self.config = config or CellularConfig()

    def generate(self, width: int, height: int, seed: int) -> Grid:
        cfg = self.config
        rng = random.Random(seed)
        current = initial_fill(width, height, cfg.fill_prob, rng)
        other = bytearray(width * height)
        for _ in range(cfg.iterations):
            step(current, other, width, height, cfg.wall_threshold)
            current, other = other, current
        enforce_border(current, width, height)
        return Grid(width, height, cells=current)
