import random

import pytest

from pcg.generators.cellular import CellularAutomaton, CellularConfig, initial_fill, step
from pcg.grid import FLOOR, Grid


def _step(grid: Grid, threshold: int = 5) -> Grid:
    dst = bytearray(len(grid.cells))
    step(grid.cells, dst, grid.width, grid.height, threshold)
    return Grid(grid.width, grid.height, cells=dst)


def test_one_iteration_matches_hand_computation():
    # Hand computation (wall counts in the 3x3 block, threshold 5):
    #   (1,1): 3 + 1 + 2 = 6 -> wall     (2,1): 3 + 0 + 1 = 4 -> floor
    #   (1,2): 1 + 2 + 1 = 4 -> floor    (2,2): 1           -> floor
    #   border cells keep >= 6 walls     -> wall
    src = Grid.from_strings([
        "#####",
        "#...#",
        "#.#.#",
        "#...#",
        "#####",
    ])
    assert _step(src).to_strings() == [
        "#####",
        "##.##",
        "#...#",
        "##.##",
        "#####",
    ]


def test_out_of_bounds_cells_count_as_walls():
    # All-floor grid: a corner sees 5 out-of-bounds cells (5 walls -> wall);
    # an edge cell sees 3 (floor); interior cells see none (floor).
    src = Grid(5, 5, fill=FLOOR)
    assert _step(src).to_strings() == [
        "#...#",
        ".....",
        ".....",
        ".....",
        "#...#",
    ]


def test_threshold_changes_outcome():
    src = Grid.from_strings([
        "#####",
        "#...#",
        "#.#.#",
        "#...#",
        "#####",
    ])
    # With threshold 7, (1,1) has 6 walls -> floor.
    assert _step(src, threshold=7).get(1, 1) == FLOOR


def test_initial_fill_respects_border_and_probability():
    cells = initial_fill(50, 40, 1.0, random.Random(1))
    assert cells.count(FLOOR) == 0
    cells = initial_fill(50, 40, 0.0, random.Random(1))
    g = Grid(50, 40, cells=cells)
    assert g.border_is_wall()
    assert g.floor_count() == 48 * 38


@pytest.mark.parametrize("size", [(64, 64), (80, 48), (7, 5)])
def test_dimensions_and_border(size):
    w, h = size
    for seed in range(5):
        g = CellularAutomaton().generate(w, h, seed)
        assert (g.width, g.height) == (w, h)
        assert len(g.cells) == w * h
        assert g.border_is_wall()


def test_determinism_same_seed_same_grid():
    gen = CellularAutomaton(CellularConfig(fill_prob=0.45, iterations=5))
    for seed in (0, 1, 42, 999):
        assert gen.generate(64, 64, seed) == gen.generate(64, 64, seed)
    # A fresh instance with an equal config also reproduces the grid.
    assert CellularAutomaton().generate(64, 64, 7) == gen.generate(64, 64, 7)


def test_different_seeds_differ():
    gen = CellularAutomaton()
    assert gen.generate(64, 64, 1) != gen.generate(64, 64, 2)


def test_does_not_touch_global_random():
    random.seed(123)
    expected = random.random()
    random.seed(123)
    CellularAutomaton().generate(32, 32, 5)
    assert random.random() == expected


def test_invalid_config():
    with pytest.raises(ValueError):
        CellularConfig(fill_prob=1.5)
    with pytest.raises(ValueError):
        CellularConfig(iterations=-1)
