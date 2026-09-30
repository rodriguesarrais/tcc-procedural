import pytest

from pcg.analysis.connectivity import components
from pcg.endpoints import find_endpoints
from pcg.generators.bsp import BSPConfig, BSPGenerator


@pytest.mark.parametrize("size", [(64, 64), (100, 60), (12, 12)])
def test_dimensions_and_border(size):
    w, h = size
    for seed in range(5):
        g = BSPGenerator().generate(w, h, seed)
        assert (g.width, g.height) == (w, h)
        assert len(g.cells) == w * h
        assert g.border_is_wall()


def test_determinism_same_seed_same_grid():
    gen = BSPGenerator()
    for seed in (0, 1, 42, 999):
        assert gen.generate(128, 128, seed) == gen.generate(128, 128, seed)
    assert BSPGenerator(BSPConfig()).generate(64, 64, 3) == gen.generate(64, 64, 3)


def test_different_seeds_differ():
    gen = BSPGenerator()
    assert gen.generate(64, 64, 1) != gen.generate(64, 64, 2)


def test_always_connected_for_200_seeds():
    gen = BSPGenerator()
    for seed in range(200):
        g = gen.generate(64, 64, seed)
        assert len(components(g)) == 1, f"seed {seed} is disconnected"
        assert find_endpoints(g) is not None


@pytest.mark.parametrize(
    "cfg",
    [
        BSPConfig(),
        BSPConfig(min_leaf_size=6, max_depth=8),
        BSPConfig(min_leaf_size=16, max_depth=4, corridor_width=2),
    ],
)
def test_tree_respects_config(cfg):
    for seed in range(20):
        g, root = BSPGenerator(cfg).generate_with_tree(128, 128, seed)
        assert len(components(g)) == 1
        leaves = root.leaves()
        assert len(leaves) <= 2 ** cfg.max_depth
        for leaf in leaves:
            assert leaf.depth <= cfg.max_depth
            assert leaf.w >= cfg.min_leaf_size and leaf.h >= cfg.min_leaf_size
            rx, ry, rw, rh = leaf.room
            m = cfg.room_margin
            assert rw >= cfg.min_room_size and rh >= cfg.min_room_size
            assert rx >= leaf.x + m and rx + rw <= leaf.x + leaf.w - m
            assert ry >= leaf.y + m and ry + rh <= leaf.y + leaf.h - m
            # Every room cell is floor.
            for y in range(ry, ry + rh):
                for x in range(rx, rx + rw):
                    assert g.get(x, y) == 1


def test_leaves_tile_the_interior():
    _, root = BSPGenerator().generate_with_tree(96, 80, 11)
    assert sum(leaf.w * leaf.h for leaf in root.leaves()) == 94 * 78


def test_max_depth_zero_gives_single_room():
    g, root = BSPGenerator(BSPConfig(max_depth=0)).generate_with_tree(40, 30, 0)
    assert root.is_leaf
    assert len(components(g)) == 1


def test_invalid_config_and_size():
    with pytest.raises(ValueError):
        BSPConfig(min_leaf_size=5, min_room_size=4, room_margin=1)
    with pytest.raises(ValueError):
        BSPConfig(split_ratio_range=(0.6, 0.4))
    with pytest.raises(ValueError):
        BSPGenerator().generate(7, 7, 0)
