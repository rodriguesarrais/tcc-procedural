"""Export sample maps (individual PNGs + a side-by-side panel) to results/samples/.

Each map is drawn with start (green), end (red) and BFS path (blue).

Examples:
    uv run python scripts/export_samples.py --n 4 --size 128
    uv run python scripts/export_samples.py --n 6 --size 64 --seed-start 100 --components
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pcg.analysis.connectivity import components, shortest_path  # noqa: E402
from pcg.endpoints import find_endpoints  # noqa: E402
from pcg.experiments.config import parse_size  # noqa: E402
from pcg.experiments.report import SampleSpec, apply_style, fig_sample_panel  # noqa: E402
from pcg.generators import GENERATORS, config_id, make_generator  # noqa: E402
from pcg.render.png import save_png  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--n", type=int, default=4, help="maps per algorithm (default: 4)")
    parser.add_argument("--size", default="128", help="grid size, e.g. 128 or 160x90 (default: 128)")
    parser.add_argument("--seed-start", type=int, default=0, help="first seed (default: 0)")
    parser.add_argument(
        "--algorithms",
        nargs="+",
        choices=sorted(GENERATORS),
        default=["ca", "bsp", "ca_cleanup"],
        help="generators to export, default configs (default: ca bsp ca_cleanup)",
    )
    parser.add_argument("--tile", type=int, default=4, help="pixels per cell in single PNGs (default: 4)")
    parser.add_argument("--components", action="store_true", help="also save a PNG colouring each component")
    parser.add_argument("--lang", choices=["pt", "en"], default="pt", help="panel label language")
    parser.add_argument("--out-dir", default="results/samples", help="output folder (default: results/samples)")
    args = parser.parse_args(argv)

    width, height = parse_size(args.size)
    seeds = list(range(args.seed_start, args.seed_start + args.n))
    out = Path(args.out_dir)
    specs = []
    for algo in args.algorithms:
        gen = make_generator(algo)
        specs.append(SampleSpec(algo, config_id(gen.config)))  # type: ignore[attr-defined]
        for seed in seeds:
            grid = gen.generate(width, height, seed)
            ends = find_endpoints(grid)
            start, end = ends if ends else (None, None)
            path = shortest_path(grid, start, end) if ends else None
            stem = f"{algo}_{width}x{height}_seed{seed}"
            save_png(grid, out / f"{stem}.png", args.tile, start, end, path)
            if args.components:
                save_png(grid, out / f"{stem}_components.png", args.tile, start, end,
                         components=components(grid))
            status = "valid" if path else "invalid"
            print(f"{stem}: {status}")

    apply_style()
    panel = fig_sample_panel(specs, (width, height), seeds, out / f"samples_panel_{width}x{height}.png", args.lang)
    print(f"panel: {panel}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
