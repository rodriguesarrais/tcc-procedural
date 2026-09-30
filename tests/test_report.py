import math
from dataclasses import replace

import numpy as np
import pytest

from pcg.experiments.config import get_experiment, sensitivity_experiment
from pcg.experiments.report import (
    build_report,
    cliffs_delta,
    cliffs_magnitude,
    holm,
    mean_ci95,
    to_latex,
    to_markdown,
    wilson_ci,
)
from pcg.experiments.runner import run_experiment


def test_wilson_ci_known_values():
    lo, hi = wilson_ci(50, 100)
    assert lo == pytest.approx(0.4038, abs=1e-4)
    assert hi == pytest.approx(0.5962, abs=1e-4)
    lo, hi = wilson_ci(100, 100)
    assert hi == pytest.approx(1.0)
    assert lo == pytest.approx(0.9630, abs=1e-4)
    assert all(math.isnan(v) for v in wilson_ci(0, 0))


def test_mean_ci95_contains_mean():
    values = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    lo, hi = mean_ci95(values)
    # t(0.975, 4) = 2.776; se = 1.5811 / sqrt(5)
    assert lo == pytest.approx(3 - 2.7764 * 0.7071, abs=1e-3)
    assert hi == pytest.approx(3 + 2.7764 * 0.7071, abs=1e-3)


def test_cliffs_delta_matches_brute_force():
    rng = np.random.default_rng(0)
    x = rng.integers(0, 10, 40).astype(float)
    y = rng.integers(2, 12, 30).astype(float)
    brute = sum(int(a > b) - int(a < b) for a in x for b in y) / (len(x) * len(y))
    assert cliffs_delta(x, y) == pytest.approx(brute)
    assert cliffs_delta(np.array([5.0, 6.0]), np.array([1.0, 2.0])) == pytest.approx(1.0)
    assert cliffs_magnitude(0.1) == "negligible"
    assert cliffs_magnitude(-0.5) == "large"


def test_holm_adjustment():
    assert holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])
    adjusted = holm([0.5, math.nan])
    assert adjusted[0] == pytest.approx(0.5) and math.isnan(adjusted[1])


def test_table_formatters():
    import pandas as pd

    df = pd.DataFrame({"metric": ["gen_time_ms"], "size": ["64×64"], "mean": [1.23456]})
    md = to_markdown(df)
    assert md.splitlines()[0] == "| metric | size | mean |"
    assert "1.2346" in md
    tex = to_latex(df)
    assert r"gen\_time\_ms" in tex and r"$\times$" in tex and r"\begin{tabular}{llr}" in tex


def test_build_report_end_to_end(tmp_path):
    raw = tmp_path / "raw"
    main = replace(get_experiment("main"), warmup=1)
    run_experiment(main, raw, seeds=range(6), sizes=[(32, 32), (48, 48)], log=None)
    cleanup = replace(get_experiment("cleanup"), warmup=1)
    run_experiment(cleanup, raw, seeds=range(6), sizes=[(32, 32), (48, 48)], log=None)
    sens = replace(sensitivity_experiment(), warmup=1)
    run_experiment(sens, raw, seeds=range(4), sizes=[(40, 40)], log=None)

    written = build_report(raw, tmp_path / "figures", tmp_path / "tables", log=None, sample_seeds=(0, 1))
    names = {p.name for p in written}
    for fig in ("fig1_gen_time_boxplot", "fig2_time_scaling", "fig3_validity",
                "fig4_floor_ratio_hist", "fig6_sensitivity", "fig7_samples"):
        assert f"{fig}.png" in names
    for table in ("summary", "validity", "tests_mann_whitney", "tests_fisher_validity", "sensitivity"):
        for ext in ("csv", "md", "tex"):
            assert f"{table}.{ext}" in names
    assert all(p.exists() and p.stat().st_size > 0 for p in written)
