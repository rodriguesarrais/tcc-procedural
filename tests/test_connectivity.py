from pcg.analysis.connectivity import bfs, components, shortest_path
from pcg.grid import Grid


def test_bfs_straight_corridor():
    g = Grid.from_strings([
        "#######",
        "#.....#",
        "#######",
    ])
    dist = bfs(g, (1, 1))
    assert dist == {(1, 1): 0, (2, 1): 1, (3, 1): 2, (4, 1): 3, (5, 1): 4}


def test_bfs_blocked_corridor():
    g = Grid.from_strings([
        "#######",
        "#..#..#",
        "#######",
    ])
    dist = bfs(g, (1, 1))
    assert dist == {(1, 1): 0, (2, 1): 1}
    assert (4, 1) not in dist


def test_bfs_goes_around_obstacle():
    g = Grid.from_strings([
        "#####",
        "#...#",
        "#.#.#",
        "#...#",
        "#####",
    ])
    dist = bfs(g, (1, 1))
    assert dist[(3, 3)] == 4
    assert dist[(3, 1)] == 2
    assert len(dist) == 8


def test_bfs_uses_four_neighbourhood_only():
    g = Grid.from_strings([
        "....",
        "#.##",
        "##.#",
    ])
    dist = bfs(g, (0, 0))
    # (2, 2) touches (1, 1) only diagonally.
    assert (2, 2) not in dist
    assert dist[(1, 1)] == 2


def test_bfs_all_wall_grid():
    g = Grid(5, 5)
    assert bfs(g, (2, 2)) == {}
    assert components(g) == []


def test_bfs_start_out_of_bounds():
    assert bfs(Grid(3, 3, fill=1), (5, 5)) == {}


def test_shortest_path():
    g = Grid.from_strings([
        "#####",
        "#...#",
        "#.#.#",
        "#...#",
        "#####",
    ])
    path = shortest_path(g, (1, 1), (3, 3))
    assert path is not None
    assert path[0] == (1, 1) and path[-1] == (3, 3)
    assert len(path) == 5
    for (ax, ay), (bx, by) in zip(path, path[1:], strict=False):
        assert abs(ax - bx) + abs(ay - by) == 1
    blocked = Grid.from_strings(["#.#.#"])
    assert shortest_path(blocked, (1, 0), (3, 0)) is None


def test_three_islands():
    g = Grid.from_strings([
        "##########",
        "#..#######",
        "#..####..#",
        "######...#",
        "#.########",
        "##########",
    ])
    comps = components(g)
    assert len(comps) == 3
    assert sorted(len(c) for c in comps) == [1, 4, 5]
    assert sum(len(c) for c in comps) == g.floor_count()


def test_diagonal_cells_are_separate_components():
    g = Grid.from_strings([
        ".#",
        "#.",
    ])
    assert len(components(g)) == 2


def test_large_grid_does_not_overflow_stack():
    g = Grid(300, 300, fill=1)
    comps = components(g)
    assert len(comps) == 1 and len(comps[0]) == 300 * 300
    assert bfs(g, (0, 0))[(299, 299)] == 598
