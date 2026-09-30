from PIL import Image

from pcg.analysis.connectivity import components
from pcg.grid import Grid
from pcg.render.png import (
    COMPONENT_COLORS,
    END_COLOR,
    FLOOR_COLOR,
    PATH_COLOR,
    START_COLOR,
    WALL_COLOR,
    render_image,
    save_png,
)


def test_render_colors_at_one_pixel_per_cell():
    g = Grid.from_strings([
        "######",
        "#....#",
        "######",
    ])
    img = render_image(g, tile_px=1, start=(1, 1), end=(4, 1), path_cells=[(2, 1)])
    assert img.size == (6, 3)
    assert img.getpixel((0, 0)) == WALL_COLOR
    assert img.getpixel((1, 1)) == START_COLOR
    assert img.getpixel((2, 1)) == PATH_COLOR
    assert img.getpixel((3, 1)) == FLOOR_COLOR
    assert img.getpixel((4, 1)) == END_COLOR


def test_components_are_coloured_largest_first():
    g = Grid.from_strings(["#...#.#"])
    img = render_image(g, tile_px=1, components=components(g))
    assert img.getpixel((1, 0)) == COMPONENT_COLORS[0]
    assert img.getpixel((5, 0)) == COMPONENT_COLORS[1]


def test_save_png_scales_by_tile(tmp_path):
    g = Grid(10, 8)
    path = save_png(g, tmp_path / "sub" / "map.png", tile_px=4)
    with Image.open(path) as img:
        assert img.size == (40, 32)
