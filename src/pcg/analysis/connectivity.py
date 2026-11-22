"""Breadth-first search and connected components over floor cells.

Everything is iterative (``collections.deque`` / explicit stacks): recursion
would overflow the call stack on 256x256 grids. Connectivity uses the
4-neighbourhood (up, down, left, right).

The public functions return coordinates, as the tests and the plan specify.
The ``*_indices`` helpers work on linear indices and are what the metrics use,
because they avoid building millions of tuples.
"""

from __future__ import annotations

from collections import deque

from pcg.grid import FLOOR, Grid

Point = tuple[int, int]


def _neighbors(i: int, width: int, height: int) -> list[int]:
    x = i % width
    out = []
    if x > 0:
        out.append(i - 1)
    if x < width - 1:
        out.append(i + 1)
    if i >= width:
        out.append(i - width)
    if i < (height - 1) * width:
        out.append(i + width)
    return out


def bfs_indices(cells: bytearray, width: int, height: int, start: int) -> list[int]:
    """BFS distances from ``start`` as a flat list; unreachable cells hold -1."""
    dist = [-1] * (width * height)
    if cells[start] != FLOOR:
        return dist
    dist[start] = 0
    queue = deque([start])
    last_row = (height - 1) * width
    while queue:
        i = queue.popleft()
        d = dist[i] + 1
        x = i % width
        # Inline neighbour expansion: this loop runs once per floor cell.
        if x > 0 and cells[i - 1] == FLOOR and dist[i - 1] < 0:
            dist[i - 1] = d
            queue.append(i - 1)
        if x < width - 1 and cells[i + 1] == FLOOR and dist[i + 1] < 0:
            dist[i + 1] = d
            queue.append(i + 1)
        if i >= width and cells[i - width] == FLOOR and dist[i - width] < 0:
            dist[i - width] = d
            queue.append(i - width)
        if i < last_row and cells[i + width] == FLOOR and dist[i + width] < 0:
            dist[i + width] = d
            queue.append(i + width)
    return dist


def bfs(grid: Grid, start: Point) -> dict[Point, int]:
    """Distances from ``start`` to every reachable floor cell.

    Returns an empty dict when ``start`` is out of bounds or not floor.
    """
    x, y = start
    if not grid.in_bounds(x, y):
        return {}
    w = grid.width
    dist = bfs_indices(grid.cells, w, grid.height, y * w + x)
    return {(i % w, i // w): d for i, d in enumerate(dist) if d >= 0}


def shortest_path(grid: Grid, start: Point, goal: Point) -> list[Point] | None:
    """One shortest 4-connected path from ``start`` to ``goal`` (inclusive), or None."""
    w, h = grid.width, grid.height
    if not (grid.in_bounds(*start) and grid.in_bounds(*goal)):
        return None
    dist = bfs_indices(grid.cells, w, h, start[1] * w + start[0])
    g = goal[1] * w + goal[0]
    if dist[g] < 0:
        return None
    # Walk back from the goal following strictly decreasing distances.
    path = [g]
    i = g
    while dist[i] > 0:
        for n in _neighbors(i, w, h):
            if dist[n] == dist[i] - 1:
                i = n
                break
        path.append(i)
    path.reverse()
    return [(i % w, i // w) for i in path]


def label_components(cells: bytearray, width: int, height: int) -> tuple[list[int], list[int]]:
    """Label 4-connected floor regions.

    Returns ``(labels, sizes)``: ``labels[i]`` is the component id of cell ``i``
    (-1 for walls) and ``sizes[k]`` is the number of cells in component ``k``.
    Components are numbered in row-major order of their first cell.
    """
    n = width * height
    labels = [-1] * n
    sizes: list[int] = []
    last_row = (height - 1) * width
    for seed in range(n):
        if cells[seed] != FLOOR or labels[seed] >= 0:
            continue
        label = len(sizes)
        labels[seed] = label
        stack = [seed]
        size = 0
        while stack:
            i = stack.pop()
            size += 1
            x = i % width
            if x > 0 and cells[i - 1] == FLOOR and labels[i - 1] < 0:
                labels[i - 1] = label
                stack.append(i - 1)
            if x < width - 1 and cells[i + 1] == FLOOR and labels[i + 1] < 0:
                labels[i + 1] = label
                stack.append(i + 1)
            if i >= width and cells[i - width] == FLOOR and labels[i - width] < 0:
                labels[i - width] = label
                stack.append(i - width)
            if i < last_row and cells[i + width] == FLOOR and labels[i + width] < 0:
                labels[i + width] = label
                stack.append(i + width)
        sizes.append(size)
    return labels, sizes


def components(grid: Grid) -> list[list[Point]]:
    """All 4-connected floor components, each as a list of ``(x, y)`` cells."""
    w = grid.width
    labels, sizes = label_components(grid.cells, w, grid.height)
    out: list[list[Point]] = [[] for _ in sizes]
    for i, label in enumerate(labels):
        if label >= 0:
            out[label].append((i % w, i // w))
    return out


def pair_connectivity(sizes: list[int]) -> float:
    """P_par = sum(a_k^2) / |F|^2: chance that two floor cells drawn with
    replacement lie in the same component. NaN when there is no floor."""
    total = 0
    squares = 0
    for a in sizes:
        total += a
        squares += a * a
    if total == 0:
        return float("nan")
    return squares / (total * total)
