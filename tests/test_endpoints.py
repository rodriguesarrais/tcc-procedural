from pcg.endpoints import find_endpoints
from pcg.grid import Grid


def test_endpoints_closest_to_corners():
    g = Grid.from_strings([
        "######",
        "#.#..#",
        "#....#",
        "#..#.#",
        "######",
    ])
    assert find_endpoints(g) == ((1, 1), (4, 3))


def test_tie_break_prefers_smaller_y_then_smaller_x():
    # (2, 1) and (1, 2) are equidistant from (0, 0): smaller y wins -> (2, 1).
    g = Grid.from_strings([
        "#####",
        "##.##",
        "#.###",
        "#####",
    ])
    start, end = find_endpoints(g)
    assert start == (2, 1)
    # (2, 1) is also closest to (4, 3), so the end falls back to (1, 2).
    assert end == (1, 2)


def test_end_tie_break():
    # (3, 2) and (2, 3) are equidistant from (4, 4): smaller y wins -> (3, 2).
    g = Grid.from_strings([
        "#####",
        "#.###",
        "###.#",
        "##.##",
        "#####",
    ])
    assert find_endpoints(g) == ((1, 1), (3, 2))


def test_fewer_than_two_floor_cells_is_invalid():
    assert find_endpoints(Grid(5, 5)) is None
    single = Grid.from_strings(["###", "#.#", "###"])
    assert find_endpoints(single) is None


def test_endpoints_are_distinct_when_one_cell_is_closest_to_both_corners():
    # The centre cell is closest to both corners; the end falls back to the
    # second-closest cell to the bottom-right corner.
    g = Grid.from_strings([
        "#########",
        "#######.#",
        "#########",
        "#########",
        "####.####",
        "#########",
        "#########",
        "#########",
        "#########",
    ])
    start, end = find_endpoints(g)
    assert start == (4, 4)
    assert end == (7, 1)


def test_endpoints_ignore_connectivity():
    g = Grid.from_strings([
        "#####",
        "#.#.#",
        "#####",
    ])
    assert find_endpoints(g) == ((1, 1), (3, 1))
