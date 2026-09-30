"""CA + cleanup variant: Cellular Automaton followed by largest-region retention.

After the standard CA run, only the largest 4-connected floor component is
kept; every other floor cell is filled with wall. The cleanup is part of the
algorithm, so it is included in the measured generation time. This quantifies
the cost of the correction against the validity it buys.
"""

from __future__ import annotations

from pcg.analysis.connectivity import label_components
from pcg.generators.cellular import CellularAutomaton, CellularConfig
from pcg.grid import WALL, Grid


def keep_largest_component(grid: Grid) -> None:
    """Fill every floor region except the largest one with ``WALL`` (in place).

    Ties are resolved in favour of the region found first in row-major order.
    """
    labels, sizes = label_components(grid.cells, grid.width, grid.height)
    if len(sizes) <= 1:
        return
    keep = sizes.index(max(sizes))
    cells = grid.cells
    for i, label in enumerate(labels):
        if label >= 0 and label != keep:
            cells[i] = WALL


class CellularCleanup:
    name = "ca_cleanup"

    def __init__(self, config: CellularConfig | None = None) -> None:
        self.config = config or CellularConfig()
        self._ca = CellularAutomaton(self.config)

    def generate(self, width: int, height: int, seed: int) -> Grid:
        grid = self._ca.generate(width, height, seed)
        keep_largest_component(grid)
        return grid
