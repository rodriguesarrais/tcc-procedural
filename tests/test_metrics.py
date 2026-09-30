import math

import pytest

from pcg.analysis.metrics import (
    METRIC_COLUMNS,
    block_densities,
    compute_metrics,
    count_dead_ends,
    spatial_cv,
)
from pcg.grid import FLOOR, Grid


def test_floor_ratio_and_dead_ends_on_corridor():
    g = Grid.from_strings([
        "#######",
        "#.....#",
        "#######",
    ])
    m = compute_metrics(g, 2_500_000)
    assert m["gen_time_ms"] == pytest.approx(2.5)
    assert m["floor_ratio"] == pytest.approx(5 / 5)
    assert m["dead_ends"] == 2
    assert m["valid"] is True
    assert m["invalid_reason"] == "none"
    assert m["path_length"] == 4
    assert m["path_straightness"] == pytest.approx(1.0)
    assert m["num_components"] == 1
    assert m["largest_component_ratio"] == pytest.approx(1.0)
    assert m["reachable_ratio"] == pytest.approx(1.0)
    assert list(m) == METRIC_COLUMNS


def test_dead_ends_on_cross_and_room():
    cross = Grid.from_strings([
        "#####",
        "##.##",
        "#...#",
        "##.##",
        "#####",
    ])
    assert count_dead_ends(cross) == 4
    room = Grid.from_strings([
        "#####",
        "#...#",
        "#...#",
        "#####",
    ])
    assert count_dead_ends(room) == 0
    # A single isolated cell has zero floor neighbours: not a dead end.
    assert count_dead_ends(Grid.from_strings(["###", "#.#", "###"])) == 0


def test_disconnected_map():
    g = Grid.from_strings([
        "######",
        "#..#.#",
        "#..#.#",
        "######",
    ])
    m = compute_metrics(g, 0)
    assert m["floor_ratio"] == pytest.approx(6 / 8)
    assert m["valid"] is False
    assert m["invalid_reason"] == "disconnected"
    assert m["path_length"] is None
    assert m["path_straightness"] is None
    assert m["num_components"] == 2
    assert m["largest_component_ratio"] == pytest.approx(4 / 6)
    assert m["reachable_ratio"] == pytest.approx(4 / 6)


def test_no_floor_map():
    m = compute_metrics(Grid(6, 6), 0)
    assert m["valid"] is False
    assert m["invalid_reason"] == "no_floor"
    assert m["floor_ratio"] == 0
    assert m["num_components"] == 0
    assert m["largest_component_ratio"] is None
    assert m["reachable_ratio"] is None
    assert m["spatial_cv"] is None


def test_path_straightness_with_detour():
    g = Grid.from_strings([
        "#######",
        "#.#...#",
        "#.#.#.#",
        "#...#.#",
        "#######",
    ])
    m = compute_metrics(g, 0)
    # Start (1,1), end (5,3): Manhattan 6, BFS path 10 (U-shaped detour).
    assert m["path_length"] == 10
    assert m["path_straightness"] == pytest.approx(6 / 10)
    assert m["dead_ends"] == 2


def test_spatial_cv_uniform_and_concentrated():
    uniform = Grid(16, 16, fill=FLOOR)
    assert block_densities(uniform) == [1.0] * 4
    assert spatial_cv(uniform) == pytest.approx(0.0)
    # Floor in one 8x8 block only: densities [1, 0, 0, 0] -> CV = sqrt(3).
    half = Grid(16, 16)
    for y in range(8):
        for x in range(8):
            half.set(x, y, FLOOR)
    assert spatial_cv(half) == pytest.approx(math.sqrt(3))


def test_block_densities_handle_partial_blocks():
    g = Grid(10, 8, fill=FLOOR)
    assert block_densities(g) == [1.0, 1.0]
