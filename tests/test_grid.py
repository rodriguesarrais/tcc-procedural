import pytest

from pcg.grid import FLOOR, WALL, Grid, enforce_border


def test_new_grid_is_all_wall_with_exact_dimensions():
    g = Grid(7, 3)
    assert (g.width, g.height) == (7, 3)
    assert len(g.cells) == 21
    assert g.floor_count() == 0
    assert g.to_rows() == [[WALL] * 7 for _ in range(3)]


def test_get_set_use_row_major_linear_index():
    g = Grid(4, 3)
    g.set(2, 1, FLOOR)
    assert g.get(2, 1) == FLOOR
    assert g.cells[1 * 4 + 2] == FLOOR
    assert g.floor_cells() == [(2, 1)]


def test_out_of_bounds_access_raises():
    g = Grid(3, 3)
    assert not g.in_bounds(3, 0)
    assert not g.in_bounds(0, -1)
    with pytest.raises(IndexError):
        g.get(3, 0)
    with pytest.raises(IndexError):
        g.set(-1, 0, FLOOR)


def test_invalid_dimensions_raise():
    with pytest.raises(ValueError):
        Grid(0, 5)
    with pytest.raises(ValueError):
        Grid(2, 2, cells=bytearray(3))


def test_copy_is_independent():
    g = Grid(3, 3)
    c = g.copy()
    c.set(1, 1, FLOOR)
    assert g.get(1, 1) == WALL
    assert c != g


def test_from_strings_round_trip():
    lines = ["#####", "#..##", "#####"]
    g = Grid.from_strings(lines)
    assert g.to_strings() == lines
    assert g.floor_cells() == [(1, 1), (2, 1)]
    assert Grid.from_rows(g.to_rows()) == g


def test_interior_count():
    assert Grid(64, 32).interior_count() == 62 * 30


def test_enforce_border():
    g = Grid(5, 4, fill=FLOOR)
    assert not g.border_is_wall()
    enforce_border(g.cells, g.width, g.height)
    assert g.border_is_wall()
    assert g.to_strings() == ["#####", "#...#", "#...#", "#####"]
