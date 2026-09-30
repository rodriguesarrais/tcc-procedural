"""Interactive map viewer (pygame-ce), intended for the oral defense.

Run with ``uv run python -m pcg.render.viewer [--size 128] [--seed 0]``.

Keys:
    1 / 2 / 3     switch to CA / BSP / CA + cleanup
    Space         next seed          Backspace   previous seed
    P             show/hide BFS path
    C             colour connected components
    S             save the current map as PNG (results/samples/)
    Esc / Q       quit
"""

from __future__ import annotations

import argparse
import os
from dataclasses import dataclass, field
from pathlib import Path

from pcg.analysis.connectivity import components, shortest_path
from pcg.endpoints import find_endpoints
from pcg.experiments.config import parse_size
from pcg.experiments.runner import time_generation
from pcg.generators import make_generator
from pcg.grid import Grid
from pcg.render.png import render_image, save_png

ALGORITHMS = {1: "ca", 2: "bsp", 3: "ca_cleanup"}
HUD_HEIGHT = 56
HUD_BG = (24, 24, 24)
HUD_TEXT = (235, 235, 235)
HUD_OK = (90, 200, 120)
HUD_BAD = (240, 100, 100)


@dataclass
class ViewerState:
    width: int
    height: int
    seed: int = 0
    algorithm: str = "ca"
    show_path: bool = True
    show_components: bool = False
    grid: Grid | None = None
    gen_time_ms: float = 0.0
    endpoints: tuple[tuple[int, int], tuple[int, int]] | None = None
    path: list[tuple[int, int]] | None = None
    comps: list[list[tuple[int, int]]] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return self.path is not None

    def regenerate(self) -> None:
        gen = make_generator(self.algorithm)
        self.grid, ns = time_generation(gen, self.width, self.height, self.seed)
        self.gen_time_ms = ns / 1e6
        self.endpoints = find_endpoints(self.grid)
        self.path = shortest_path(self.grid, *self.endpoints) if self.endpoints else None
        self.comps = components(self.grid)

    def overlays(self) -> dict:
        start, end = self.endpoints if self.endpoints else (None, None)
        return {
            "start": start,
            "end": end,
            "path_cells": self.path if self.show_path else None,
            "components": self.comps if self.show_components else None,
        }


def run(size: tuple[int, int], seed: int, tile: int, out_dir: Path, exit_after: int | None = None) -> None:
    import pygame  # imported lazily: only the viewer needs pygame-ce

    width, height = size
    state = ViewerState(width, height, seed)
    state.regenerate()

    pygame.display.init()  # no audio subsystem needed
    pygame.font.init()
    screen = pygame.display.set_mode((width * tile, height * tile + HUD_HEIGHT))
    pygame.display.set_caption("PCG dungeons: CA vs BSP")
    font = pygame.font.Font(None, 22)
    clock = pygame.time.Clock()
    message = ""
    frames = 0
    running = True
    dirty = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                key = event.key
                if key in (pygame.K_ESCAPE, pygame.K_q):
                    running = False
                elif key in (pygame.K_1, pygame.K_2, pygame.K_3):
                    state.algorithm = ALGORITHMS[key - pygame.K_0]
                    state.regenerate()
                elif key == pygame.K_SPACE:
                    state.seed += 1
                    state.regenerate()
                elif key == pygame.K_BACKSPACE:
                    state.seed = max(0, state.seed - 1)
                    state.regenerate()
                elif key == pygame.K_p:
                    state.show_path = not state.show_path
                elif key == pygame.K_c:
                    state.show_components = not state.show_components
                elif key == pygame.K_s and state.grid is not None:
                    path = out_dir / f"viewer_{state.algorithm}_{width}x{height}_seed{state.seed}.png"
                    save_png(state.grid, path, tile, **state.overlays())
                    message = f"saved {path}"
                dirty = True

        if dirty and state.grid is not None:
            img = render_image(state.grid, tile, **state.overlays())
            surface = pygame.image.frombytes(img.tobytes(), img.size, "RGB")
            screen.fill(HUD_BG)
            screen.blit(surface, (0, HUD_HEIGHT))
            status = "valid" if state.valid else "invalid"
            line1 = (
                f"{state.algorithm}  |  seed {state.seed}  |  {width}x{height}  |  "
                f"gen {state.gen_time_ms:.2f} ms  |  components {len(state.comps)}"
            )
            screen.blit(font.render(line1, True, HUD_TEXT), (8, 6))
            screen.blit(font.render(status, True, HUD_OK if state.valid else HUD_BAD), (8, 30))
            hint = message or "1/2/3 algorithm  Space/Backspace seed  P path  C components  S save"
            screen.blit(font.render(hint, True, HUD_TEXT), (90, 30))
            pygame.display.flip()
            dirty = False

        clock.tick(30)
        frames += 1
        if exit_after is not None and frames >= exit_after:
            running = False
    pygame.quit()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--size", default="128", help="grid size, e.g. 128 or 160x90 (default: 128)")
    parser.add_argument("--seed", type=int, default=0, help="initial seed (default: 0)")
    parser.add_argument("--tile", type=int, default=5, help="pixels per cell (default: 5)")
    parser.add_argument("--out-dir", default="results/samples", help="folder for saved PNGs")
    parser.add_argument("--exit-after", type=int, help=argparse.SUPPRESS)  # smoke tests
    args = parser.parse_args(argv)
    os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
    run(parse_size(args.size), args.seed, args.tile, Path(args.out_dir), args.exit_after)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
