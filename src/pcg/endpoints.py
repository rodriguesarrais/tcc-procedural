"""Start/end placement rule, identical for every generator.

The rule deliberately ignores connectivity. If the end were chosen as "the
farthest reachable cell", every map would be valid by construction and the
validity metric would be meaningless.

* Start: floor cell closest to the top-left corner ``(0, 0)``.
* End: floor cell closest to the bottom-right corner ``(w-1, h-1)``,
  excluding the start cell so that the two endpoints are always distinct.

Distance is Euclidean (squared distance is compared, which gives the same
order). Ties are broken by smaller ``y``, then smaller ``x``.
"""

from __future__ import annotations

from pcg.grid import FLOOR, Grid

Point = tuple[int, int]


def find_endpoints(grid: Grid) -> tuple[Point, Point] | None:
    """Return ``(start, end)``, or ``None`` if there are fewer than two floor cells."""
    w, h = grid.width, grid.height
    ex, ey = w - 1, h - 1
    start_key: tuple[int, int, int] | None = None
    # Keep the two best candidates for the end, in case the best one is the start.
    end_keys: list[tuple[int, int, int]] = []
    for i, v in enumerate(grid.cells):
        if v != FLOOR:
            continue
        x, y = i % w, i // w
        sk = (x * x + y * y, y, x)
        if start_key is None or sk < start_key:
            start_key = sk
        ek = ((ex - x) ** 2 + (ey - y) ** 2, y, x)
        if len(end_keys) < 2:
            end_keys.append(ek)
            end_keys.sort()
        elif ek < end_keys[1]:
            end_keys[1] = ek
            end_keys.sort()
    if start_key is None or len(end_keys) < 2:
        return None
    start = (start_key[2], start_key[1])
    end_key = end_keys[0]
    if (end_key[2], end_key[1]) == start:
        end_key = end_keys[1]
    return start, (end_key[2], end_key[1])
