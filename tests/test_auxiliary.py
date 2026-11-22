import math

import pytest

from pcg.analysis.connectivity import label_components, pair_connectivity
from pcg.experiments import bsp_profile
from pcg.experiments.pairs import pair_connectivity_rows
from pcg.experiments.runner import run_batch
from pcg.experiments.config import get_experiment
from pcg.generators import bsp as bsp_module
from pcg.generators.bsp import BSPGenerator
from pcg.grid import FLOOR


def test_pair_connectivity_formula():
    assert pair_connectivity([10]) == 1.0
    assert pair_connectivity([3, 1]) == pytest.approx((9 + 1) / 16)
    assert pair_connectivity([1, 1, 1, 1]) == pytest.approx(0.25)
    assert math.isnan(pair_connectivity([]))


def test_pair_connectivity_rows_match_experiment_rows():
    spec = get_experiment("main").generators[0]  # ca
    rows = list(run_batch(spec, (32, 32), range(5), warmup=0))
    out = list(pair_connectivity_rows(rows))
    assert [r["seed"] for r in out] == list(range(5))
    for src, res in zip(rows, out):
        assert res["num_components"] == src["num_components"]
        assert 0.0 < res["p_pair"] <= 1.0
        if src["num_components"] == 1:
            assert res["p_pair"] == 1.0


def test_pair_connectivity_rows_detects_mismatch():
    spec = get_experiment("main").generators[1]  # bsp, always one component
    row = next(run_batch(spec, (32, 32), [0], warmup=0))
    row["num_components"] = 2
    with pytest.raises(ValueError):
        list(pair_connectivity_rows([row]))


def test_counting_carve_does_not_change_map_and_counts_floor():
    gen = BSPGenerator()
    calls, cells, rows, floor = bsp_profile.count_carving(gen, 64, 64, 7)
    grid = gen.generate(64, 64, 7)
    assert floor == sum(1 for c in grid.cells if c == FLOOR)
    # 64 leaves at most -> rooms + 2 corridor legs per internal node
    assert calls > 0 and rows > 0
    assert cells >= floor  # overlaps are counted again
    _, sizes = label_components(grid.cells, 64, 64)
    assert sizes == [floor]


def test_patched_carve_restores_original_and_keeps_rng_sequence():
    original = bsp_module._carve
    gen = BSPGenerator()
    _, tree_full = gen.generate_with_tree(64, 64, 3)
    with bsp_profile.patched_carve(bsp_profile._no_carve):
        grid_empty, tree_empty = gen.generate_with_tree(64, 64, 3)
    assert bsp_module._carve is original
    assert all(c != FLOOR for c in grid_empty.cells)
    rooms_full = [leaf.room for leaf in tree_full.leaves()]
    rooms_empty = [leaf.room for leaf in tree_empty.leaves()]
    assert rooms_full == rooms_empty


def test_profile_size_rows():
    rows = list(bsp_profile.profile_size(48, 48, range(3), warmup=1))
    assert [r["seed"] for r in rows] == [0, 1, 2]
    for r in rows:
        assert set(r) == set(bsp_profile.PROFILE_COLUMNS)
        assert r["total_ns"] > 0 and r["no_carve_ns"] > 0
    assert bsp_module._carve is not bsp_profile._no_carve
