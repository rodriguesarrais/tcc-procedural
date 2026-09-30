"""Build the statistical tables and article figures from the experiment CSVs.

Examples:
    uv run python scripts/make_figures.py
    uv run python scripts/make_figures.py --lang en
    uv run python scripts/make_figures.py --density-seeds 200   # faster fig. 5
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from pcg.experiments.report import build_report  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw-dir", default="results/raw", help="folder with main/sensitivity/cleanup CSVs")
    parser.add_argument("--figures-dir", default="results/figures", help="output folder for PNG figures")
    parser.add_argument("--tables-dir", default="results/tables", help="output folder for tables")
    parser.add_argument("--lang", choices=["pt", "en"], default="pt", help="figure label language (default: pt)")
    parser.add_argument(
        "--density-seeds",
        type=int,
        help="seeds regenerated for the density heat map (default: all seeds in the CSV)",
    )
    parser.add_argument(
        "--sample-seeds",
        type=int,
        nargs="+",
        default=[0, 1, 2, 3],
        help="seeds shown in the sample panel (default: 0 1 2 3)",
    )
    args = parser.parse_args(argv)
    written = build_report(
        args.raw_dir,
        args.figures_dir,
        args.tables_dir,
        lang=args.lang,
        density_seeds=args.density_seeds,
        sample_seeds=args.sample_seeds,
    )
    print(f"wrote {len(written)} files:")
    for p in written:
        print(f"  {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
