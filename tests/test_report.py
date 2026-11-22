import math
from dataclasses import replace

import numpy as np
import pytest
from scipy import stats

from pcg.experiments.config import get_experiment, sensitivity_experiment
from pcg.experiments.report import (
    TEST_METRICS,
    build_report,
    cliffs_delta,
    cliffs_magnitude,
    comparison_tests,
    holm,
    mcnemar_validity_tests,
    mean_ci95,
    to_latex,
    to_markdown,
    validity_tests,
    wilcoxon_paired_tests,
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
    for table in ("summary", "validity", "tests_mann_whitney", "tests_fisher_validity",
                  "tests_wilcoxon_paired", "tests_mcnemar_validity", "sensitivity"):
        for ext in ("csv", "md", "tex"):
            assert f"{table}.{ext}" in names
    assert all(p.exists() and p.stat().st_size > 0 for p in written)


# --- tests that follow the Metodologia: independent vs paired pairs ------------


def _frame(rows):
    import pandas as pd

    df = pd.DataFrame(rows)
    df["size"] = df["width"].astype(str) + "×" + df["height"].astype(str)
    df["cells"] = df["width"] * df["height"]
    return df


def _three_algorithms(n=12):
    rng = np.random.default_rng(1)
    rows = []
    for seed in range(n):
        base = float(rng.normal(10, 2))
        ca_valid = seed % 3 != 0
        for algo, value, valid in (
            ("ca", base, ca_valid),
            ("ca_cleanup", base + (0.0 if seed < 2 else float(rng.normal(1, 0.5))), True),
            ("bsp", float(rng.normal(5, 1)), True),
        ):
            row = {"algorithm": algo, "width": 32, "height": 32, "seed": seed, "valid": valid}
            row.update({m: value for m in TEST_METRICS})
            rows.append(row)
    return _frame(rows)


def test_mann_whitney_and_fisher_skip_paired_pair():
    df = _three_algorithms()
    mw = comparison_tests(df)
    pairs = set(zip(mw["algorithm_a"], mw["algorithm_b"]))
    assert pairs == {("ca", "bsp"), ("ca_cleanup", "bsp")}
    assert len(mw) == len(TEST_METRICS) * 2
    fi = validity_tests(df)
    assert set(zip(fi["algorithm_a"], fi["algorithm_b"])) == {("ca", "bsp"), ("ca_cleanup", "bsp")}


def test_wilcoxon_paired_by_seed_drops_zeros_and_kerby_r():
    df = _three_algorithms()
    # shuffle rows so pairing must use the seed, not the row order
    df = df.sample(frac=1.0, random_state=3).reset_index(drop=True)
    out = wilcoxon_paired_tests(df)
    assert len(out) == len(TEST_METRICS)
    assert set(zip(out["algorithm_a"], out["algorithm_b"])) == {("ca", "ca_cleanup")}
    row = out[out["metric"] == "floor_ratio"].iloc[0]

    ca = df[df["algorithm"] == "ca"].set_index("seed")["floor_ratio"]
    cl = df[df["algorithm"] == "ca_cleanup"].set_index("seed")["floor_ratio"]
    d = (cl - ca.reindex(cl.index)).to_numpy()
    d = d[d != 0]
    assert row["n_pairs"] == 12 and row["n_nonzero"] == len(d) == 10
    ranks = stats.rankdata(np.abs(d))
    s_pos, s_neg = ranks[d > 0].sum(), ranks[d < 0].sum()
    assert row["s_plus"] == pytest.approx(s_pos)
    assert row["s_minus"] == pytest.approx(s_neg)
    assert row["r"] == pytest.approx((s_pos - s_neg) / (s_pos + s_neg))
    assert row["p_value"] == pytest.approx(stats.wilcoxon(d, alternative="two-sided").pvalue)
    assert out["p_holm"].tolist() == pytest.approx(holm(out["p_value"].tolist()))


def test_wilcoxon_all_zero_differences():
    rows = []
    for seed in range(5):
        for algo in ("ca", "ca_cleanup"):
            row = {"algorithm": algo, "width": 16, "height": 16, "seed": seed, "valid": True}
            row.update({m: 1.0 for m in TEST_METRICS})
            rows.append(row)
    out = wilcoxon_paired_tests(_frame(rows))
    assert (out["n_nonzero"] == 0).all()
    assert (out["p_value"] == 1.0).all()
    assert out["r"].isna().all()


def test_mcnemar_exact_uses_discordant_pairs_only():
    df = _three_algorithms()
    out = mcnemar_validity_tests(df)
    assert len(out) == 1
    row = out.iloc[0]
    # ca invalid on seeds 0, 3, 6, 9; ca_cleanup always valid
    assert row["only_a_valid"] == 0 and row["only_b_valid"] == 4
    assert row["both_valid"] == 8 and row["both_invalid"] == 0
    assert row["p_value"] == pytest.approx(2 * 0.5**4)
    assert row["p_holm"] == pytest.approx(row["p_value"])


def test_mcnemar_no_discordant_pairs():
    rows = []
    for seed in range(4):
        for algo in ("ca", "ca_cleanup"):
            row = {"algorithm": algo, "width": 16, "height": 16, "seed": seed, "valid": True}
            row.update({m: 1.0 for m in TEST_METRICS})
            rows.append(row)
    out = mcnemar_validity_tests(_frame(rows))
    assert out.iloc[0]["p_value"] == 1.0
