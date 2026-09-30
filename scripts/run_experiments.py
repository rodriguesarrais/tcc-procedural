"""Run the experiments and write one CSV per experiment to results/raw/.

Examples:
    uv run python scripts/run_experiments.py --experiment main
    uv run python scripts/run_experiments.py --experiment sensitivity
    uv run python scripts/run_experiments.py --experiment all
    uv run python scripts/run_experiments.py --experiment main --seeds 10 --sizes 64 128
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pcg.experiments.config import EXPERIMENTS, get_experiment  # noqa: E402
from pcg.experiments.runner import run_experiment  # noqa: E402


def parse_size(value: str) -> tuple[int, int]:
    """Accept ``128`` (square) or ``160x90``."""
    try:
        if "x" in value.lower():
            w, h = value.lower().split("x", 1)
            return int(w), int(h)
        n = int(value)
        return n, n
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid size {value!r}; use 128 or 160x90") from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--experiment",
        choices=[*EXPERIMENTS, "all"],
        default="main",
        help="experiment to run (default: main)",
    )
    parser.add_argument(
        "--seeds",
        type=int,
        help="number of seeds, starting at --seed-start (default: the experiment's own)",
    )
    parser.add_argument("--seed-start", type=int, default=0, help="first seed (default: 0)")
    parser.add_argument(
        "--sizes",
        type=parse_size,
        nargs="+",
        help="grid sizes, e.g. 64 128 256 or 160x90 (default: the experiment's own)",
    )
    parser.add_argument("--warmup", type=int, help="warm-up generations per batch (default: 20)")
    parser.add_argument("--out-dir", default="results/raw", help="output folder (default: results/raw)")
    args = parser.parse_args(argv)

    names = list(EXPERIMENTS) if args.experiment == "all" else [args.experiment]
    for name in names:
        exp = get_experiment(name)
        if args.warmup is not None:
            exp = replace(exp, warmup=args.warmup)
        n_seeds = args.seeds if args.seeds is not None else exp.n_seeds
        seeds = range(args.seed_start, args.seed_start + n_seeds)
        run_experiment(exp, args.out_dir, seeds=seeds, sizes=args.sizes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
