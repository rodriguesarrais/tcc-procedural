"""PNG export of grids with optional start/end/path/component overlays."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from pathlib import Path

from PIL import Image

from pcg.grid import FLOOR, Grid

Point = tuple[int, int]
RGB = tuple[int, int, int]

WALL_COLOR: RGB = (48, 48, 48)
FLOOR_COLOR: RGB = (255, 255, 255)
START_COLOR: RGB = (0, 170, 60)
END_COLOR: RGB = (220, 30, 30)
PATH_COLOR: RGB = (40, 110, 230)

# Distinct, colour-blind-friendly hues for disconnected components (Okabe-Ito
# plus extras); the largest component is drawn in the first colour.
COMPONENT_COLORS: tuple[RGB, ...] = (
    (86, 180, 233),
    (230, 159, 0),
    (0, 158, 115),
    (240, 228, 66),
    (204, 121, 167),
    (213, 94, 0),
    (0, 114, 178),
    (153, 153, 153),
    (170, 220, 120),
    (255, 180, 200),
)


def render_image(
    grid: Grid,
    tile_px: int = 4,
    start: Point | None = None,
    end: Point | None = None,
    path_cells: Iterable[Point] | None = None,
    components: Sequence[Sequence[Point]] | None = None,
) -> Image.Image:
    """Build an RGB image of ``grid`` scaled by ``tile_px`` (nearest neighbour)."""
    w, h = grid.width, grid.height
    wall = bytes(WALL_COLOR)
    floor = bytes(FLOOR_COLOR)
    data = bytearray(b"".join(floor if v == FLOOR else wall for v in grid.cells))

    def paint(x: int, y: int, color: RGB) -> None:
        i = 3 * (y * w + x)
        data[i : i + 3] = bytes(color)

    if components:
        ordered = sorted(components, key=len, reverse=True)
        for k, comp in enumerate(ordered):
            color = COMPONENT_COLORS[k % len(COMPONENT_COLORS)]
            for x, y in comp:
                paint(x, y, color)
    if path_cells:
        for x, y in path_cells:
            paint(x, y, PATH_COLOR)
    if start is not None:
        paint(*start, START_COLOR)
    if end is not None:
        paint(*end, END_COLOR)

    img = Image.frombytes("RGB", (w, h), bytes(data))
    if tile_px != 1:
        img = img.resize((w * tile_px, h * tile_px), Image.Resampling.NEAREST)
        if tile_px >= 3:
            # Enlarge the endpoints so they stay visible at small tile sizes.
            for point, color in ((start, START_COLOR), (end, END_COLOR)):
                if point is not None:
                    _mark(img, point, tile_px, color)
    return img


def _mark(img: Image.Image, point: Point, tile_px: int, color: RGB) -> None:
    x, y = point
    r = tile_px  # one extra tile around the cell
    x0, y0 = max(0, x * tile_px - r), max(0, y * tile_px - r)
    x1 = min(img.width, (x + 1) * tile_px + r)
    y1 = min(img.height, (y + 1) * tile_px + r)
    img.paste(color, (x0, y0, x1, y1))


def save_png(
    grid: Grid,
    path: str | Path,
    tile_px: int = 4,
    start: Point | None = None,
    end: Point | None = None,
    path_cells: Iterable[Point] | None = None,
    components: Sequence[Sequence[Point]] | None = None,
) -> Path:
    """Render ``grid`` and write it to ``path`` (parent folders are created)."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    render_image(grid, tile_px, start, end, path_cells, components).save(out)
    return out
