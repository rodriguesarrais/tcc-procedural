"""Batch execution: timed generation, per-map metrics and CSV output.

Timing protocol (section 7.1 of the plan):
* ``time.perf_counter_ns()`` wraps ``generator.generate(...)`` and nothing else;
* 20 warm-up generations (discarded) before each batch;
* the garbage collector is disabled during each measurement;
* BFS and metrics are computed afterwards, outside the measured interval.
"""

from __future__ import annotations

import csv
import dataclasses
import gc
import json
import os
import platform
import subprocess
import time
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pcg.analysis.metrics import METRIC_COLUMNS, compute_metrics
from pcg.experiments.config import ExperimentConfig, GeneratorSpec, Size
from pcg.generators import Generator
from pcg.grid import Grid

ID_COLUMNS = ["algorithm", "width", "height", "seed", "config_id"]
CSV_COLUMNS = ID_COLUMNS + METRIC_COLUMNS

# Warm-up seeds are taken far away from the measured seeds.
WARMUP_SEED_OFFSET = 1_000_000_000


def time_generation(generator: Generator, width: int, height: int, seed: int) -> tuple[Grid, int]:
    """Generate one map; return it with the elapsed time in nanoseconds."""
    gc_was_enabled = gc.isenabled()
    gc.disable()
    try:
        t0 = time.perf_counter_ns()
        grid = generator.generate(width, height, seed)
        t1 = time.perf_counter_ns()
    finally:
        if gc_was_enabled:
            gc.enable()
    return grid, t1 - t0


def run_batch(
    spec: GeneratorSpec,
    size: Size,
    seeds: Iterable[int],
    warmup: int = 20,
) -> Iterator[dict[str, Any]]:
    """Yield one CSV row per seed for a single (algorithm, config, size) batch."""
    generator = spec.build()
    width, height = size
    cid = spec.config_id
    for i in range(warmup):
        generator.generate(width, height, WARMUP_SEED_OFFSET + i)
    gc.collect()
    for seed in seeds:
        grid, elapsed_ns = time_generation(generator, width, height, seed)
        row: dict[str, Any] = {
            "algorithm": spec.algorithm,
            "width": width,
            "height": height,
            "seed": seed,
            "config_id": cid,
        }
        row.update(compute_metrics(grid, elapsed_ns))
        yield row


# --- environment metadata -----------------------------------------------------


def _cpu_model() -> str:
    system = platform.system()
    try:
        if system == "Linux":
            with open("/proc/cpuinfo", encoding="utf-8") as fh:
                for line in fh:
                    if line.lower().startswith("model name"):
                        return line.split(":", 1)[1].strip()
        elif system == "Darwin":
            out = subprocess.run(
                ["sysctl", "-n", "machdep.cpu.brand_string"],
                capture_output=True, text=True, check=True,
            )
            return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return platform.processor() or "unknown"


def _ram_bytes() -> int | None:
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (AttributeError, ValueError, OSError):
        pass
    if platform.system() == "Windows":
        import ctypes

        class MemoryStatus(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        status = MemoryStatus()
        status.dwLength = ctypes.sizeof(MemoryStatus)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):  # type: ignore[attr-defined]
            return int(status.ullTotalPhys)
    return None


def _git_commit() -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True, text=True, check=True,
            cwd=Path(__file__).resolve().parent,
        )
        return out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def environment_info() -> dict[str, Any]:
    ram = _ram_bytes()
    return {
        "date_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "os": platform.platform(),
        "machine": platform.machine(),
        "cpu": _cpu_model(),
        "cpu_count": os.cpu_count(),
        "ram_gb": round(ram / 1024**3, 2) if ram else None,
        "git_commit": _git_commit(),
    }


def write_environment(out_dir: Path, experiment: ExperimentConfig, seeds: range, sizes: Iterable[Size]) -> Path:
    """Merge this run's metadata into ``environment.json`` under the experiment name."""
    path = out_dir / "environment.json"
    data: dict[str, Any] = {}
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}
    info = environment_info()
    info["experiment"] = {
        "name": experiment.name,
        "seeds": [seeds.start, seeds.stop - 1] if len(seeds) else [],
        "n_seeds": len(seeds),
        "sizes": [f"{w}x{h}" for w, h in sizes],
        "warmup": experiment.warmup,
        "generators": [
            {"algorithm": g.algorithm, "config": dataclasses.asdict(g.config)}
            for g in experiment.generators
        ],
    }
    data[experiment.name] = info
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return path


# --- experiment ---------------------------------------------------------------


def _fmt(value: Any) -> Any:
    return "" if value is None else value


def run_experiment(
    experiment: ExperimentConfig,
    out_dir: str | Path = "results/raw",
    seeds: range | None = None,
    sizes: Iterable[Size] | None = None,
    log: Callable[[str], None] | None = print,
) -> Path:
    """Run every batch of ``experiment`` and write ``<out_dir>/<name>.csv``.

    Batches are ordered size-first so that all algorithms of one size run
    close together in time.
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    seeds = experiment.seeds if seeds is None else seeds
    sizes = tuple(experiment.sizes if sizes is None else sizes)
    write_environment(out, experiment, seeds, sizes)

    csv_path = out / experiment.output_name
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for size in sizes:
            for spec in experiment.generators:
                started = time.perf_counter()
                n = valid = 0
                total_ms = 0.0
                for row in run_batch(spec, size, seeds, experiment.warmup):
                    writer.writerow({k: _fmt(v) for k, v in row.items()})
                    n += 1
                    valid += bool(row["valid"])
                    total_ms += row["gen_time_ms"]
                fh.flush()
                if log and n:
                    log(
                        f"[{experiment.name}] {spec.label} {size[0]}x{size[1]}: "
                        f"{n} maps, mean gen {total_ms / n:.3f} ms, "
                        f"valid {100 * valid / n:.1f}% "
                        f"(batch wall time {time.perf_counter() - started:.1f} s)"
                    )
    if log:
        log(f"[{experiment.name}] wrote {csv_path}")
    return csv_path
