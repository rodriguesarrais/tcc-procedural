"""Binary Space Partitioning (rooms-and-corridors) dungeon generator.

1. Root node: the whole grid minus its 1-cell border.
2. Recursive split. A node becomes a leaf at ``max_depth`` or when no
   orientation can be cut without producing a child smaller than
   ``min_leaf_size``. Orientation: vertical cut if width/height > 1.25,
   horizontal if height/width > 1.25, otherwise random (falling back to the
   other orientation if the drawn one is not feasible). The cut position is
   drawn uniformly from ``split_ratio_range`` and clamped so that both
   children keep at least ``min_leaf_size``.
3. One random rectangular room per leaf, at least ``room_margin`` cells away
   from the leaf edges and at least ``min_room_size`` on each side.
4. Bottom-up connection: for every internal node, the centre of a random room
   of the left subtree is joined to the centre of a random room of the right
   subtree by an L-shaped corridor (horizontal-first or vertical-first, drawn
   at random). By induction every subtree is connected, so the map is too.
5. The border is forced to ``WALL``.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from pcg.grid import FLOOR, Grid, enforce_border

Room = tuple[int, int, int, int]  # x, y, width, height


@dataclass(frozen=True)
class BSPConfig:
    min_leaf_size: int = 10
    max_depth: int = 6
    split_ratio_range: tuple[float, float] = (0.4, 0.6)
    room_margin: int = 1
    min_room_size: int = 4
    corridor_width: int = 1

    def __post_init__(self) -> None:
        lo, hi = self.split_ratio_range
        if not 0.0 < lo <= hi < 1.0:
            raise ValueError("split_ratio_range must satisfy 0 < lo <= hi < 1")
        if self.max_depth < 0:
            raise ValueError("max_depth must be >= 0")
        if self.min_room_size < 1 or self.room_margin < 0 or self.corridor_width < 1:
            raise ValueError("min_room_size and corridor_width must be >= 1, room_margin >= 0")
        if self.min_leaf_size < self.min_room_size + 2 * self.room_margin:
            raise ValueError("min_leaf_size must be >= min_room_size + 2 * room_margin")


@dataclass(slots=True)
class BSPNode:
    x: int
    y: int
    w: int
    h: int
    depth: int
    left: BSPNode | None = None
    right: BSPNode | None = None
    room: Room | None = field(default=None)

    @property
    def is_leaf(self) -> bool:
        return self.left is None

    def leaves(self) -> list[BSPNode]:
        out: list[BSPNode] = []
        stack = [self]
        while stack:
            node = stack.pop()
            if node.left is None:
                out.append(node)
            else:
                stack.append(node.right)  # type: ignore[arg-type]
                stack.append(node.left)
        return out


def _carve(cells: bytearray, width: int, height: int, x0: int, y0: int, x1: int, y1: int) -> None:
    """Set the inclusive rectangle (x0, y0)-(x1, y1) to FLOOR, clamped to the interior."""
    x0 = max(x0, 1)
    y0 = max(y0, 1)
    x1 = min(x1, width - 2)
    y1 = min(y1, height - 2)
    for y in range(y0, y1 + 1):
        row = y * width
        for x in range(x0, x1 + 1):
            cells[row + x] = FLOOR


class BSPGenerator:
    name = "bsp"

    def __init__(self, config: BSPConfig | None = None) -> None:
        self.config = config or BSPConfig()

    # --- public API -----------------------------------------------------------

    def generate(self, width: int, height: int, seed: int) -> Grid:
        return self.generate_with_tree(width, height, seed)[0]

    def generate_with_tree(self, width: int, height: int, seed: int) -> tuple[Grid, BSPNode]:
        """Same as :meth:`generate`, also returning the BSP tree (tests, figures)."""
        cfg = self.config
        need = cfg.min_room_size + 2 * cfg.room_margin
        if width - 2 < need or height - 2 < need:
            raise ValueError(f"grid {width}x{height} is too small for one room of size {need}")
        rng = random.Random(seed)
        cells = bytearray(width * height)  # all WALL
        root = BSPNode(1, 1, width - 2, height - 2, 0)
        self._split(root, rng)
        for leaf in root.leaves():
            self._place_room(leaf, cells, width, height, rng)
        self._connect(root, cells, width, height, rng)
        enforce_border(cells, width, height)
        return Grid(width, height, cells=cells), root

    # --- steps ----------------------------------------------------------------

    def _split(self, node: BSPNode, rng: random.Random) -> None:
        cfg = self.config
        if node.depth >= cfg.max_depth:
            return
        can_vertical = node.w >= 2 * cfg.min_leaf_size
        can_horizontal = node.h >= 2 * cfg.min_leaf_size
        if not (can_vertical or can_horizontal):
            return
        if node.w / node.h > 1.25:
            vertical = True
        elif node.h / node.w > 1.25:
            vertical = False
        else:
            vertical = rng.random() < 0.5
        if vertical and not can_vertical:
            vertical = False
        elif not vertical and not can_horizontal:
            vertical = True

        size = node.w if vertical else node.h
        lo, hi = cfg.split_ratio_range
        cut = int(size * rng.uniform(lo, hi))
        cut = min(max(cut, cfg.min_leaf_size), size - cfg.min_leaf_size)

        d = node.depth + 1
        if vertical:
            node.left = BSPNode(node.x, node.y, cut, node.h, d)
            node.right = BSPNode(node.x + cut, node.y, node.w - cut, node.h, d)
        else:
            node.left = BSPNode(node.x, node.y, node.w, cut, d)
            node.right = BSPNode(node.x, node.y + cut, node.w, node.h - cut, d)
        self._split(node.left, rng)
        self._split(node.right, rng)

    def _place_room(
        self, leaf: BSPNode, cells: bytearray, width: int, height: int, rng: random.Random
    ) -> None:
        cfg = self.config
        m = cfg.room_margin
        avail_w = leaf.w - 2 * m
        avail_h = leaf.h - 2 * m
        rw = rng.randint(min(cfg.min_room_size, avail_w), avail_w)
        rh = rng.randint(min(cfg.min_room_size, avail_h), avail_h)
        rx = rng.randint(leaf.x + m, leaf.x + m + avail_w - rw)
        ry = rng.randint(leaf.y + m, leaf.y + m + avail_h - rh)
        leaf.room = (rx, ry, rw, rh)
        _carve(cells, width, height, rx, ry, rx + rw - 1, ry + rh - 1)

    def _connect(
        self, node: BSPNode, cells: bytearray, width: int, height: int, rng: random.Random
    ) -> list[Room]:
        """Post-order traversal; returns the rooms of the subtree rooted at ``node``."""
        if node.left is None or node.right is None:
            return [node.room] if node.room else []
        left_rooms = self._connect(node.left, cells, width, height, rng)
        right_rooms = self._connect(node.right, cells, width, height, rng)
        ax, ay, aw, ah = rng.choice(left_rooms)
        bx, by, bw, bh = rng.choice(right_rooms)
        x1, y1 = ax + aw // 2, ay + ah // 2
        x2, y2 = bx + bw // 2, by + bh // 2
        cw = self.config.corridor_width - 1
        if rng.random() < 0.5:
            # Horizontal first, then vertical.
            _carve(cells, width, height, min(x1, x2), y1, max(x1, x2) + cw, y1 + cw)
            _carve(cells, width, height, x2, min(y1, y2), x2 + cw, max(y1, y2) + cw)
        else:
            # Vertical first, then horizontal.
            _carve(cells, width, height, x1, min(y1, y2), x1 + cw, max(y1, y2) + cw)
            _carve(cells, width, height, min(x1, x2), y2, max(x1, x2) + cw, y2 + cw)
        return left_rooms + right_rooms
