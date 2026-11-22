"""Pair connectivity P_par (Equation eq:par of the article) for the experiment maps.

Regenerates every map listed in the main and cleanup CSVs from its seed and
config id (outside any timed interval) and writes:
* results/raw/pair_connectivity.csv  (one row per map);
* results/tables/pair_connectivity.{csv,md,tex}  (mean, median, min and share
  of maps with P_par = 1, per algorithm and size).

Example:
    uv run python scripts/pair_connectivity.py
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd  # noqa: E402

from pcg.experiments.pairs import PAIR_COLUMNS, pair_connectivity_rows  # noqa: E402
from pcg.experiments.report import export_table, ordered_algorithms, ordered_sizes  # noqa: E402


def summary(df: pd.DataFrame) -> pd.DataFrame:
    df = df.assign(
        size=df["width"].astype(str) + "×" + df["height"].astype(str),
        cells=df["width"] * df["height"],
    )
    rows = []
    for algo in ordered_algorithms(df):
        for size in ordered_sizes(df):
            sub = df[(df["algorithm"] == algo) & (df["size"] == size)]["p_pair"]
            if sub.empty:
                continue
            rows.append({
                "algorithm": algo,
                "size": size,
                "n": len(sub),
                "p_pair_mean": sub.mean(),
                "p_pair_median": sub.median(),
                "p_pair_min": sub.min(),
                "disconnected_pairs_mean": 1.0 - sub.mean(),
                "share_p_pair_1": float((sub == 1.0).mean()),
            })
    return pd.DataFrame(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--raw-dir", default="results/raw", help="folder with main.csv and cleanup.csv")
    parser.add_argument("--tables-dir", default="results/tables", help="output folder for the summary table")
    args = parser.parse_args(argv)
    raw = Path(args.raw_dir)
    sources = [raw / name for name in ("main.csv", "cleanup.csv") if (raw / name).exists()]
    if not sources:
        print(f"no main.csv or cleanup.csv in {raw}", file=sys.stderr)
        return 1
    out_path = raw / "pair_connectivity.csv"
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=PAIR_COLUMNS)
        writer.writeheader()
        for src in sources:
            print(f"regenerating maps from {src}")
            with src.open(newline="", encoding="utf-8") as fin:
                for row in pair_connectivity_rows(csv.DictReader(fin), log=print):
                    writer.writerow(row)
    table = summary(pd.read_csv(out_path))
    print(f"wrote {out_path}")
    for p in export_table(table, Path(args.tables_dir), "pair_connectivity"):
        print(f"wrote {p}")
    print(table.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
