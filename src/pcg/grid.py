"""Tile grid model shared by every generator and by the analysis layer.

Storage is a single linear ``bytearray`` indexed by ``y * width + x``. Both
generators write into this same structure through direct indices, so neither
algorithm receives a storage-level advantage over the other.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

WALL = 0
FLOOR = 1


class Grid:
    """Rectangular grid of ``WALL``/``FLOOR`` tiles."""

    __slots__ = ("width", "height", "cells")

    def __init__(
        self,
        width: int,
        height: int,
        fill: int = WALL,
        cells: bytearray | None = None,
    ) -> None:
        if width <= 0 or height <= 0:
            raise ValueError(f"grid dimensions must be positive, got {width}x{height}")
        self.width = width
        self.height = height
        if cells is None:
            cells = bytearray([fill]) * (width * height)
        elif len(cells) != width * height:
            raise ValueError(f"expected {width * height} cells, got {len(cells)}")
        self.cells = cells

    # --- construction helpers -------------------------------------------------

    @classmethod
    def from_rows(cls, rows: Sequence[Sequence[int]]) -> Grid:
        height = len(rows)
        width = len(rows[0]) if height else 0
        if any(len(row) != width for row in rows):
            raise ValueError("all rows must have the same length")
        cells = bytearray()
        for row in rows:
            cells.extend(row)
        return cls(width, height, cells=cells)

    @classmethod
    def from_strings(cls, lines: Iterable[str], floor: str = ".", wall: str = "#") -> Grid:
        """Build a grid from text such as ``["#####", "#..##"]`` (handy in tests)."""
        rows: list[list[int]] = []
        for line in lines:
            row: list[int] = []
            for ch in line:
                if ch == floor:
                    row.append(FLOOR)
                elif ch == wall:
                    row.append(WALL)
                else:
                    raise ValueError(f"unexpected tile character {ch!r}")
            rows.append(row)
        return cls.from_rows(rows)

    # --- cell access ----------------------------------------------------------

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def get(self, x: int, y: int) -> int:
        if not self.in_bounds(x, y):
            raise IndexError(f"({x}, {y}) is outside a {self.width}x{self.height} grid")
        return self.cells[y * self.width + x]

    def set(self, x: int, y: int, value: int) -> None:
        if not self.in_bounds(x, y):
            raise IndexError(f"({x}, {y}) is outside a {self.width}x{self.height} grid")
        self.cells[y * self.width + x] = value

    def copy(self) -> Grid:
        return Grid(self.width, self.height, cells=bytearray(self.cells))

    # --- queries --------------------------------------------------------------

    def floor_cells(self) -> list[tuple[int, int]]:
        w = self.width
        return [(i % w, i // w) for i, v in enumerate(self.cells) if v == FLOOR]

    def floor_count(self) -> int:
        return self.cells.count(FLOOR)

    def interior_count(self) -> int:
        """Number of cells that are not on the outer border."""
        return max(0, self.width - 2) * max(0, self.height - 2)

    def border_is_wall(self) -> bool:
        w, h, c = self.width, self.height, self.cells
        if any(c[x] != WALL or c[(h - 1) * w + x] != WALL for x in range(w)):
            return False
        return all(c[y * w] == WALL and c[y * w + w - 1] == WALL for y in range(h))

    # --- conversion -----------------------------------------------------------

    def to_rows(self) -> list[list[int]]:
        w = self.width
        return [list(self.cells[y * w : (y + 1) * w]) for y in range(self.height)]

    def to_strings(self, floor: str = ".", wall: str = "#") -> list[str]:
        return ["".join(floor if v == FLOOR else wall for v in row) for row in self.to_rows()]

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Grid):
            return NotImplemented
        return (
            self.width == other.width
            and self.height == other.height
            and self.cells == other.cells
        )

    def __repr__(self) -> str:
        return f"Grid({self.width}x{self.height}, floor={self.floor_count()})"


def enforce_border(cells: bytearray, width: int, height: int) -> None:
    """Set every outer-border cell to ``WALL`` in place.

    Used as the final step of every generator, so its (small) cost is part of
    the measured time for all algorithms alike.
    """
    last_row = (height - 1) * width
    for x in range(width):
        cells[x] = WALL
        cells[last_row + x] = WALL
    for y in range(height):
        row = y * width
        cells[row] = WALL
        cells[row + width - 1] = WALL
