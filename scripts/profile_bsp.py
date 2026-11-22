"""Auxiliary BSP profile: carving vs. other steps, and carving counts.

Default BSP config, seeds 0-999, sizes 64, 128 and 256. Not part of the main
protocol; see ``pcg.experiments.bsp_profile`` for the method. Writes:
* results/raw/profile_bsp.csv  (one row per seed and size);
* results/raw/profile_bsp_environment.json  (same fields as environment.json);
* results/tables/profile_bsp.{csv,md,tex}  (means, carve fraction, growth ratios).

Example:
    uv run python scripts/profile_bsp.py
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import pandas as pd  # noqa: E402

from pcg.experiments.bsp_profile import PROFILE_COLUMNS, profile_size  # noqa: E402
from pcg.experiments.config import parse_size  # noqa: E402
from pcg.experiments.report import export_table  # noqa: E402
from pcg.experiments.runner import environment_info  # noqa: E402

RATIO_KEYS = ("total_ms_mean", "no_carve_ms_mean", "cells_written_mean", "rows_carved_mean", "floor_cells_mean")


def summary(df: pd.DataFrame) -> pd.DataFrame:
    """Means per size; ``*_ratio_prev`` divides by the previous (smaller) size."""
    rows = []
    prev: dict[str, float] | None = None
    for (w, h), sub in df.groupby(["width", "height"], sort=True):
        total = sub["total_ns"].mean() / 1e6
        no_carve = sub["no_carve_ns"].mean() / 1e6
        row: dict[str, float | str | int] = {
            "size": f"{w}×{h}",
            "n": len(sub),
            "total_ms_mean": total,
            "no_carve_ms_mean": no_carve,
            "carve_ms_mean": total - no_carve,
            "carve_fraction": (total - no_carve) / total,
            "carve_calls_mean": sub["carve_calls"].mean(),
            "cells_written_mean": sub["cells_written"].mean(),
            "rows_carved_mean": sub["rows_carved"].mean(),
            "floor_cells_mean": sub["floor_cells"].mean(),
        }
        for key in RATIO_KEYS:
            row[f"{key}_ratio_prev"] = row[key] / prev[key] if prev else float("nan")  # type: ignore[operator]
        rows.append(row)
        prev = row  # type: ignore[assignment]
    return pd.DataFrame(rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--seeds", type=int, default=1000, help="seeds per size, from 0 (default: 1000)")
    parser.add_argument("--sizes", nargs="+", default=["64", "128", "256"], help="grid sizes (default: 64 128 256)")
    parser.add_argument("--warmup", type=int, default=20, help="warm-up generations per size (default: 20)")
    parser.add_argument("--raw-dir", default="results/raw", help="output folder for the per-seed CSV")
    parser.add_argument("--tables-dir", default="results/tables", help="output folder for the summary table")
    args = parser.parse_args(argv)
    raw = Path(args.raw_dir)
    raw.mkdir(parents=True, exist_ok=True)
    env = environment_info()
    env["experiment"] = {
        "name": "profile_bsp",
        "seeds": [0, args.seeds - 1],
        "sizes": args.sizes,
        "warmup": args.warmup,
    }
    (raw / "profile_bsp_environment.json").write_text(json.dumps(env, indent=2), encoding="utf-8")
    out_path = raw / "profile_bsp.csv"
    with out_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=PROFILE_COLUMNS)
        writer.writeheader()
        for spec in args.sizes:
            width, height = parse_size(spec)
            print(f"profiling bsp {width}x{height}")
            for row in profile_size(width, height, range(args.seeds), warmup=args.warmup):
                writer.writerow(row)
            fh.flush()
    table = summary(pd.read_csv(out_path))
    print(f"wrote {out_path}")
    for p in export_table(table, Path(args.tables_dir), "profile_bsp"):
        print(f"wrote {p}")
    print(table.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
