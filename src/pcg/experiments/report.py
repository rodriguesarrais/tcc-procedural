"""Statistical report and article figures (section 8 of the plan).

Reads the CSVs in ``results/raw`` and writes:
* tables (CSV + Markdown + LaTeX) to ``results/tables``;
* figures (PNG, 300 dpi, white background) to ``results/figures``.

This is the only layer that uses NumPy/pandas/SciPy/matplotlib. The density
heat map and the sample panel regenerate maps from the seeds and config ids
stored in the CSV, which is possible because generation is deterministic.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from scipy import stats  # noqa: E402

from pcg.analysis.connectivity import shortest_path  # noqa: E402
from pcg.endpoints import find_endpoints  # noqa: E402
from pcg.generators import generator_from_id, parse_config_id  # noqa: E402
from pcg.render.png import (  # noqa: E402
    END_COLOR,
    FLOOR_COLOR,
    PATH_COLOR,
    START_COLOR,
    WALL_COLOR,
    render_image,
)

# --- style --------------------------------------------------------------------

# Categorical colours follow the entity (never the rank). Validated for
# colour-vision deficiency on a white surface (all pairs of the three slots).
ALGO_ORDER = ["ca", "bsp", "ca_cleanup"]
ALGO_COLORS = {"ca": "#2a78d6", "bsp": "#eb6834", "ca_cleanup": "#1baf7a"}

INK = "#0b0b0b"
INK_SECONDARY = "#52514e"
INK_MUTED = "#898781"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"

# Single-hue sequential ramp (blue), near-white -> dark.
SEQUENTIAL = LinearSegmentedColormap.from_list(
    "seq_blue",
    ["#f7fafe", "#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"],
)

DPI = 300
FULL_WIDTH_IN = 6.5  # A4 text width with ~2.5 cm margins

LABELS: dict[str, dict[str, str]] = {
    "pt": {
        "ca": "Autômato Celular",
        "bsp": "BSP",
        "ca_cleanup": "AC + limpeza",
        "size": "Tamanho da grade",
        "gen_time_log": "Tempo de geração (ms, escala log)",
        "cells_log": "Número de células (escala log)",
        "mean_time_log": "Tempo médio de geração (ms, escala log)",
        "valid_pct": "Mapas válidos (%)",
        "floor_ratio": "Proporção de chão (floor_ratio)",
        "maps": "Número de mapas",
        "density": "Frequência de chão por posição",
        "validity": "Validade (%)",
        "mean_floor_ratio": "floor_ratio médio",
        "fill_prob": "fill_prob",
        "iterations": "iterations",
        "min_leaf_size": "min_leaf_size",
        "max_depth": "max_depth",
        "seed": "semente",
        "valid": "válido",
        "invalid": "inválido",
        "start": "Início",
        "end": "Fim",
        "path": "Caminho BFS",
        "wall": "Parede",
        "floor": "Chão",
        "slope": "inclinação",
    },
    "en": {
        "ca": "Cellular Automaton",
        "bsp": "BSP",
        "ca_cleanup": "CA + cleanup",
        "size": "Grid size",
        "gen_time_log": "Generation time (ms, log scale)",
        "cells_log": "Number of cells (log scale)",
        "mean_time_log": "Mean generation time (ms, log scale)",
        "valid_pct": "Valid maps (%)",
        "floor_ratio": "Floor ratio (floor_ratio)",
        "maps": "Number of maps",
        "density": "Floor frequency per position",
        "validity": "Validity (%)",
        "mean_floor_ratio": "Mean floor_ratio",
        "fill_prob": "fill_prob",
        "iterations": "iterations",
        "min_leaf_size": "min_leaf_size",
        "max_depth": "max_depth",
        "seed": "seed",
        "valid": "valid",
        "invalid": "invalid",
        "start": "Start",
        "end": "End",
        "path": "BFS path",
        "wall": "Wall",
        "floor": "Floor",
        "slope": "slope",
    },
}

SUMMARY_METRICS = [
    "gen_time_ms",
    "floor_ratio",
    "largest_component_ratio",
    "spatial_cv",
    "path_length",
]
TEST_METRICS = SUMMARY_METRICS + [
    "num_components",
    "reachable_ratio",
    "dead_ends",
    "path_straightness",
]

# Independent samples: Mann-Whitney + Cliff's delta, Fisher for validity.
INDEPENDENT_PAIRS: tuple[tuple[str, str], ...] = (("ca", "bsp"), ("ca_cleanup", "bsp"))
# Same seeds, same CA run before cleanup: Wilcoxon signed-rank, exact McNemar.
PAIRED_PAIRS: tuple[tuple[str, str], ...] = (("ca", "ca_cleanup"),)


def apply_style() -> None:
    plt.rcParams.update({
        "figure.dpi": 100,
        "savefig.dpi": DPI,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
        "font.size": 9,
        "axes.titlesize": 9.5,
        "axes.labelsize": 9,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "legend.fontsize": 8,
        "legend.frameon": False,
        "text.color": INK,
        "axes.labelcolor": INK_SECONDARY,
        "axes.edgecolor": AXIS,
        "axes.linewidth": 0.8,
        "xtick.color": INK_SECONDARY,
        "ytick.color": INK_SECONDARY,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.grid.axis": "y",
        "grid.color": GRID,
        "grid.linewidth": 0.6,
        "grid.linestyle": "-",
        "axes.axisbelow": True,
        "lines.linewidth": 1.5,
    })


# --- data loading -------------------------------------------------------------


def load_csv(path: Path) -> pd.DataFrame | None:
    if not path.exists():
        return None
    df = pd.read_csv(path)
    df["valid"] = df["valid"].astype(str).str.lower() == "true"
    df["size"] = df["width"].astype(str) + "×" + df["height"].astype(str)
    df["cells"] = df["width"] * df["height"]
    return df


def ordered_algorithms(df: pd.DataFrame) -> list[str]:
    present = list(dict.fromkeys(df["algorithm"]))
    return [a for a in ALGO_ORDER if a in present] + [a for a in present if a not in ALGO_ORDER]


def ordered_sizes(df: pd.DataFrame) -> list[str]:
    sizes = df[["size", "cells", "width"]].drop_duplicates().sort_values(["cells", "width"])
    return list(sizes["size"])


# --- statistics ---------------------------------------------------------------


def mean_ci95(values: np.ndarray) -> tuple[float, float]:
    """Student-t 95% confidence interval of the mean."""
    n = len(values)
    if n < 2:
        return math.nan, math.nan
    mean = float(np.mean(values))
    se = float(np.std(values, ddof=1)) / math.sqrt(n)
    t = float(stats.t.ppf(0.975, n - 1))
    return mean - t * se, mean + t * se


def wilson_ci(successes: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """Wilson score interval for a binomial proportion."""
    if n == 0:
        return math.nan, math.nan
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def cliffs_delta(x: np.ndarray, y: np.ndarray) -> float:
    """Cliff's delta = P(X > Y) - P(X < Y), computed from the Mann-Whitney U."""
    n1, n2 = len(x), len(y)
    if n1 == 0 or n2 == 0:
        return math.nan
    u1 = stats.mannwhitneyu(x, y, alternative="two-sided").statistic
    return 2.0 * float(u1) / (n1 * n2) - 1.0


def cliffs_magnitude(delta: float) -> str:
    """Thresholds from Romano et al. (2006)."""
    if math.isnan(delta):
        return ""
    d = abs(delta)
    if d < 0.147:
        return "negligible"
    if d < 0.33:
        return "small"
    if d < 0.474:
        return "medium"
    return "large"


def holm(pvalues: Sequence[float]) -> list[float]:
    """Holm-Bonferroni adjusted p-values (NaNs are ignored and kept)."""
    idx = [i for i, p in enumerate(pvalues) if not math.isnan(p)]
    order = sorted(idx, key=lambda i: pvalues[i])
    m = len(order)
    adjusted = [math.nan] * len(pvalues)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvalues[i]))
        adjusted[i] = running
    return adjusted


# --- tables -------------------------------------------------------------------


def summary_table(df: pd.DataFrame, metrics: Sequence[str] = SUMMARY_METRICS) -> pd.DataFrame:
    rows = []
    for metric in metrics:
        for algo in ordered_algorithms(df):
            for size in ordered_sizes(df):
                values = df.loc[(df["algorithm"] == algo) & (df["size"] == size), metric].dropna()
                if values.empty:
                    continue
                arr = values.to_numpy(dtype=float)
                q1, med, q3 = np.percentile(arr, [25, 50, 75])
                lo, hi = mean_ci95(arr)
                rows.append({
                    "metric": metric,
                    "algorithm": algo,
                    "size": size,
                    "n": len(arr),
                    "mean": arr.mean(),
                    "std": arr.std(ddof=1) if len(arr) > 1 else math.nan,
                    "median": med,
                    "q1": q1,
                    "q3": q3,
                    "iqr": q3 - q1,
                    "ci95_low": lo,
                    "ci95_high": hi,
                })
    return pd.DataFrame(rows)


def validity_table(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for algo in ordered_algorithms(df):
        for size in ordered_sizes(df):
            sub = df[(df["algorithm"] == algo) & (df["size"] == size)]
            if sub.empty:
                continue
            n, k = len(sub), int(sub["valid"].sum())
            lo, hi = wilson_ci(k, n)
            rows.append({
                "algorithm": algo,
                "size": size,
                "n": n,
                "valid": k,
                "rate": k / n,
                "wilson_low": lo,
                "wilson_high": hi,
                "disconnected": int((sub["invalid_reason"] == "disconnected").sum()),
                "no_floor": int((sub["invalid_reason"] == "no_floor").sum()),
            })
    return pd.DataFrame(rows)


def present_pairs(df: pd.DataFrame, pairs: Sequence[tuple[str, str]]) -> list[tuple[str, str]]:
    algos = set(df["algorithm"])
    return [(a, b) for a, b in pairs if a in algos and b in algos]


def comparison_tests(
    df: pd.DataFrame,
    metrics: Sequence[str] = TEST_METRICS,
    pairs: Sequence[tuple[str, str]] = INDEPENDENT_PAIRS,
) -> pd.DataFrame:
    """Mann-Whitney U + Cliff's delta per metric, size and independent pair (one Holm family)."""
    rows = []
    for size in ordered_sizes(df):
        for a, b in present_pairs(df, pairs):
            for metric in metrics:
                x = df.loc[(df["algorithm"] == a) & (df["size"] == size), metric].dropna().to_numpy(float)
                y = df.loc[(df["algorithm"] == b) & (df["size"] == size), metric].dropna().to_numpy(float)
                if len(x) == 0 or len(y) == 0:
                    continue
                if np.all(x == x[0]) and np.all(y == x[0]):
                    u, p = math.nan, 1.0  # identical constant samples
                else:
                    res = stats.mannwhitneyu(x, y, alternative="two-sided")
                    u, p = float(res.statistic), float(res.pvalue)
                delta = 2.0 * u / (len(x) * len(y)) - 1.0 if not math.isnan(u) else 0.0
                rows.append({
                    "size": size,
                    "algorithm_a": a,
                    "algorithm_b": b,
                    "metric": metric,
                    "n_a": len(x),
                    "n_b": len(y),
                    "median_a": float(np.median(x)),
                    "median_b": float(np.median(y)),
                    "u_statistic": u,
                    "p_value": p,
                    "cliffs_delta": delta,
                    "effect": cliffs_magnitude(delta),
                })
    out = pd.DataFrame(rows)
    if not out.empty:
        out["p_holm"] = holm(out["p_value"].tolist())
    return out


def validity_tests(df: pd.DataFrame, pairs: Sequence[tuple[str, str]] = INDEPENDENT_PAIRS) -> pd.DataFrame:
    """Fisher's exact test on the 2x2 valid/invalid table of each independent pair (one Holm family)."""
    rows = []
    for size in ordered_sizes(df):
        for a, b in present_pairs(df, pairs):
            sa = df[(df["algorithm"] == a) & (df["size"] == size)]
            sb = df[(df["algorithm"] == b) & (df["size"] == size)]
            if sa.empty or sb.empty:
                continue
            va, vb = int(sa["valid"].sum()), int(sb["valid"].sum())
            table = [[va, len(sa) - va], [vb, len(sb) - vb]]
            res = stats.fisher_exact(table)
            rows.append({
                "size": size,
                "algorithm_a": a,
                "algorithm_b": b,
                "valid_a": va,
                "n_a": len(sa),
                "valid_b": vb,
                "n_b": len(sb),
                "rate_diff": va / len(sa) - vb / len(sb),
                "odds_ratio": float(res.statistic),
                "p_value": float(res.pvalue),
            })
    out = pd.DataFrame(rows)
    if not out.empty:
        out["p_holm"] = holm(out["p_value"].tolist())
    return out


def paired_by_seed(df: pd.DataFrame, a: str, b: str, size: str, columns: Sequence[str]) -> pd.DataFrame:
    """Rows of ``a`` and ``b`` at ``size`` joined on the seed (suffixes ``_a`` and ``_b``)."""
    cols = ["seed", *columns]
    sa = df.loc[(df["algorithm"] == a) & (df["size"] == size), cols]
    sb = df.loc[(df["algorithm"] == b) & (df["size"] == size), cols]
    if sa["seed"].duplicated().any() or sb["seed"].duplicated().any():
        raise ValueError(f"duplicate seeds for {a}/{b} at {size}")
    return sa.merge(sb, on="seed", suffixes=("_a", "_b"))


def wilcoxon_paired_tests(
    df: pd.DataFrame,
    metrics: Sequence[str] = TEST_METRICS,
    pairs: Sequence[tuple[str, str]] = PAIRED_PAIRS,
) -> pd.DataFrame:
    """Two-sided Wilcoxon signed-rank test per metric and size on seed-paired samples.

    Differences are ``b - a`` (cleanup minus CA); zero differences are dropped. The
    effect size is Kerby's matched-pairs rank-biserial r = (S+ - S-) / (S+ + S-).
    Path metrics are NaN on invalid maps, so only seeds valid in both are compared.
    """
    rows = []
    for size in ordered_sizes(df):
        for a, b in present_pairs(df, pairs):
            for metric in metrics:
                joined = paired_by_seed(df, a, b, size, [metric]).dropna()
                if joined.empty:
                    continue
                d = (joined[f"{metric}_b"] - joined[f"{metric}_a"]).to_numpy(float)
                nz = d[d != 0]
                if len(nz) == 0:
                    stat, p, s_pos, s_neg, r = math.nan, 1.0, 0.0, 0.0, math.nan
                else:
                    ranks = stats.rankdata(np.abs(nz))
                    s_pos, s_neg = float(ranks[nz > 0].sum()), float(ranks[nz < 0].sum())
                    r = (s_pos - s_neg) / (s_pos + s_neg)
                    res = stats.wilcoxon(nz, alternative="two-sided")
                    stat, p = float(res.statistic), float(res.pvalue)
                rows.append({
                    "size": size,
                    "algorithm_a": a,
                    "algorithm_b": b,
                    "metric": metric,
                    "n_pairs": len(d),
                    "n_nonzero": len(nz),
                    "n_positive": int((nz > 0).sum()),
                    "n_negative": int((nz < 0).sum()),
                    "median_a": float(joined[f"{metric}_a"].median()),
                    "median_b": float(joined[f"{metric}_b"].median()),
                    "median_diff": float(np.median(d)),
                    "w_statistic": stat,
                    "s_plus": s_pos,
                    "s_minus": s_neg,
                    "r": r,
                    "effect": cliffs_magnitude(r),
                    "p_value": p,
                })
    out = pd.DataFrame(rows)
    if not out.empty:
        out["p_holm"] = holm(out["p_value"].tolist())
    return out


def mcnemar_validity_tests(df: pd.DataFrame, pairs: Sequence[tuple[str, str]] = PAIRED_PAIRS) -> pd.DataFrame:
    """Exact McNemar test (binomial on the discordant pairs) for seed-paired validity."""
    rows = []
    for size in ordered_sizes(df):
        for a, b in present_pairs(df, pairs):
            joined = paired_by_seed(df, a, b, size, ["valid"])
            if joined.empty:
                continue
            va, vb = joined["valid_a"].astype(bool), joined["valid_b"].astype(bool)
            only_a, only_b = int((va & ~vb).sum()), int((~va & vb).sum())
            discordant = only_a + only_b
            p = float(stats.binomtest(min(only_a, only_b), discordant, 0.5).pvalue) if discordant else 1.0
            rows.append({
                "size": size,
                "algorithm_a": a,
                "algorithm_b": b,
                "n_pairs": len(joined),
                "both_valid": int((va & vb).sum()),
                "both_invalid": int((~va & ~vb).sum()),
                "only_a_valid": only_a,
                "only_b_valid": only_b,
                "p_value": p,
            })
    out = pd.DataFrame(rows)
    if not out.empty:
        out["p_holm"] = holm(out["p_value"].tolist())
    return out


def sensitivity_table(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (algo, cid), sub in df.groupby(["algorithm", "config_id"], sort=False):
        params = parse_config_id(cid)
        n, k = len(sub), int(sub["valid"].sum())
        lo, hi = wilson_ci(k, n)
        row = {"algorithm": algo}
        keys = ("fill_prob", "iterations") if algo.startswith("ca") else ("min_leaf_size", "max_depth")
        row["param_1"] = f"{keys[0]}={params.get(keys[0], '')}"
        row["param_2"] = f"{keys[1]}={params.get(keys[1], '')}"
        row.update({
            "n": n,
            "valid_rate": k / n,
            "wilson_low": lo,
            "wilson_high": hi,
            "floor_ratio_mean": sub["floor_ratio"].mean(),
            "num_components_mean": sub["num_components"].mean(),
            "largest_component_ratio_mean": sub["largest_component_ratio"].mean(),
            "spatial_cv_mean": sub["spatial_cv"].mean(),
            "gen_time_ms_mean": sub["gen_time_ms"].mean(),
            "config_id": cid,
        })
        rows.append(row)
    return pd.DataFrame(rows)


def _fmt_cell(value: object) -> str:
    if isinstance(value, float | np.floating):
        v = float(value)
        if math.isnan(v):
            return ""
        if v != 0 and (abs(v) < 1e-3 or abs(v) >= 1e6):
            return f"{v:.3e}"
        return f"{v:.4f}"
    return str(value)


def to_markdown(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    lines = [
        "| " + " | ".join(cols) + " |",
        "| " + " | ".join("---" for _ in cols) + " |",
    ]
    for _, row in df.iterrows():
        lines.append("| " + " | ".join(_fmt_cell(row[c]) for c in cols) + " |")
    return "\n".join(lines) + "\n"


def _latex_escape(text: str) -> str:
    for a, b in (("_", r"\_"), ("%", r"\%"), ("&", r"\&"), ("#", r"\#"), ("×", r"$\times$")):
        text = text.replace(a, b)
    return text


def to_latex(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    align = "".join("r" if pd.api.types.is_numeric_dtype(df[c]) else "l" for c in cols)
    lines = [
        rf"\begin{{tabular}}{{{align}}}",
        r"\hline",
        " & ".join(_latex_escape(c) for c in cols) + r" \\",
        r"\hline",
    ]
    for _, row in df.iterrows():
        lines.append(" & ".join(_latex_escape(_fmt_cell(row[c])) for c in cols) + r" \\")
    lines += [r"\hline", r"\end{tabular}"]
    return "\n".join(lines) + "\n"


def export_table(df: pd.DataFrame, out_dir: Path, name: str) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = [out_dir / f"{name}.csv", out_dir / f"{name}.md", out_dir / f"{name}.tex"]
    df.to_csv(paths[0], index=False)
    paths[1].write_text(to_markdown(df), encoding="utf-8")
    paths[2].write_text(to_latex(df), encoding="utf-8")
    return paths


# --- figures ------------------------------------------------------------------


def _save(fig: plt.Figure, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path


def _legend_handles(algos: Sequence[str], lang: str) -> list[Patch]:
    return [Patch(facecolor=ALGO_COLORS.get(a, INK_MUTED), label=LABELS[lang].get(a, a)) for a in algos]


def fig_time_boxplot(df: pd.DataFrame, path: Path, lang: str = "pt") -> Path:
    L = LABELS[lang]
    algos, sizes = ordered_algorithms(df), ordered_sizes(df)
    fig, ax = plt.subplots(figsize=(FULL_WIDTH_IN, 3.2))
    n = len(algos)
    width = 0.8 / n
    for j, algo in enumerate(algos):
        data = [df.loc[(df["algorithm"] == algo) & (df["size"] == s), "gen_time_ms"].to_numpy() for s in sizes]
        pos = [i + (j - (n - 1) / 2) * width for i in range(len(sizes))]
        color = ALGO_COLORS.get(algo, INK_MUTED)
        ax.boxplot(
            data,
            positions=pos,
            widths=width * 0.8,
            patch_artist=True,
            showfliers=True,
            boxprops={"facecolor": color, "edgecolor": color, "alpha": 0.9},
            medianprops={"color": "white", "linewidth": 1.5},
            whiskerprops={"color": color, "linewidth": 1},
            capprops={"color": color, "linewidth": 1},
            flierprops={"marker": "o", "markersize": 2, "markerfacecolor": color,
                        "markeredgecolor": "none", "alpha": 0.5},
        )
    ax.set_yscale("log")
    ax.set_xticks(range(len(sizes)), sizes)
    ax.set_xlabel(L["size"])
    ax.set_ylabel(L["gen_time_log"])
    ax.legend(handles=_legend_handles(algos, lang), loc="upper left", ncols=n)
    return _save(fig, path)


def fig_time_scaling(df: pd.DataFrame, path: Path, lang: str = "pt") -> Path:
    L = LABELS[lang]
    fig, ax = plt.subplots(figsize=(FULL_WIDTH_IN * 0.62, 3.2))
    for algo in ordered_algorithms(df):
        sub = df[df["algorithm"] == algo]
        g = sub.groupby("cells")["gen_time_ms"]
        cells = np.array(sorted(sub["cells"].unique()), dtype=float)
        means = np.array([g.get_group(c).mean() for c in cells])
        cis = np.array([mean_ci95(g.get_group(c).to_numpy(float)) for c in cells])
        yerr = np.clip(np.vstack([means - cis[:, 0], cis[:, 1] - means]), 0, None)
        slope = np.polyfit(np.log10(cells), np.log10(means), 1)[0] if len(cells) > 1 else math.nan
        color = ALGO_COLORS.get(algo, INK_MUTED)
        ax.errorbar(
            cells, means, yerr=yerr, color=color, marker="o", markersize=5,
            markeredgecolor="white", markeredgewidth=1.2, linewidth=2, capsize=0,
            label=f"{L.get(algo, algo)} ({L['slope']} {slope:.2f})",
        )
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.grid(True, which="major", axis="both")
    ticks = df[["cells", "size"]].drop_duplicates().sort_values("cells")
    sep = "." if lang == "pt" else ","
    labels = [f"{c:,}".replace(",", sep) + f"\n({s})" for c, s in zip(ticks["cells"], ticks["size"], strict=True)]
    ax.set_xticks(ticks["cells"].to_numpy(float), labels)
    ax.xaxis.set_minor_formatter(plt.NullFormatter())
    ax.set_xlabel(L["cells_log"])
    ax.set_ylabel(L["mean_time_log"])
    ax.legend(loc="upper left")
    return _save(fig, path)


def fig_validity(df: pd.DataFrame, path: Path, lang: str = "pt") -> Path:
    L = LABELS[lang]
    table = validity_table(df)
    algos, sizes = ordered_algorithms(df), ordered_sizes(df)
    fig, ax = plt.subplots(figsize=(FULL_WIDTH_IN, 3.0))
    n = len(algos)
    width = min(0.7 / n, 0.22)
    for j, algo in enumerate(algos):
        sub = table[table["algorithm"] == algo].set_index("size").reindex(sizes)
        x = np.arange(len(sizes)) + (j - (n - 1) / 2) * width
        rate = sub["rate"].to_numpy() * 100
        err = np.vstack([rate - sub["wilson_low"].to_numpy() * 100, sub["wilson_high"].to_numpy() * 100 - rate])
        err = np.clip(err, 0, None)  # guard against rounding at 0% / 100%
        ax.bar(x, rate, width=width * 0.92, color=ALGO_COLORS.get(algo, INK_MUTED),
               label=L.get(algo, algo), edgecolor="white", linewidth=1)
        ax.errorbar(x, rate, yerr=err, fmt="none", ecolor=INK, elinewidth=0.9, capsize=2.5)
        for xi, r, hi in zip(x, rate, sub["wilson_high"].to_numpy() * 100, strict=True):
            ax.text(xi, hi + 1.5, f"{r:.1f}", ha="center", va="bottom", fontsize=7, color=INK_SECONDARY)
    ax.set_ylim(0, 112)
    ax.set_yticks(range(0, 101, 20))
    ax.set_xticks(range(len(sizes)), sizes)
    ax.set_xlabel(L["size"])
    ax.set_ylabel(L["valid_pct"])
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncols=n)
    return _save(fig, path)


def fig_floor_ratio_hist(df: pd.DataFrame, path: Path, lang: str = "pt") -> Path:
    L = LABELS[lang]
    algos, sizes = ordered_algorithms(df), ordered_sizes(df)
    fig, axes = plt.subplots(1, len(sizes), figsize=(FULL_WIDTH_IN, 2.6), sharey=True, squeeze=False)
    lo = max(0.0, float(df["floor_ratio"].min()) - 0.02)
    hi = min(1.0, float(df["floor_ratio"].max()) + 0.02)
    bins = np.linspace(lo, hi, 41)
    for ax, size in zip(axes[0], sizes, strict=True):
        for algo in algos:
            values = df.loc[(df["algorithm"] == algo) & (df["size"] == size), "floor_ratio"].dropna()
            color = ALGO_COLORS.get(algo, INK_MUTED)
            ax.hist(values, bins=bins, color=color, alpha=0.25, linewidth=0)
            ax.hist(values, bins=bins, color=color, histtype="step", linewidth=1.5)
        ax.set_title(size, color=INK)
    axes[0][0].set_ylabel(L["maps"])
    axes[0][len(sizes) // 2].set_xlabel(L["floor_ratio"])
    fig.tight_layout()
    fig.legend(handles=_legend_handles(algos, lang), loc="upper center", ncols=len(algos),
               bbox_to_anchor=(0.5, 0.0))
    return _save(fig, path)


def mean_density(algorithm: str, config_id: str, width: int, height: int, seeds: Sequence[int]) -> np.ndarray:
    """Per-position floor frequency over regenerated maps."""
    gen = generator_from_id(algorithm, config_id)
    acc = np.zeros((height, width), dtype=np.float64)
    for seed in seeds:
        grid = gen.generate(width, height, int(seed))
        acc += np.frombuffer(bytes(grid.cells), dtype=np.uint8).reshape(height, width)
    return acc / max(1, len(seeds))


def fig_density_heatmap(
    df: pd.DataFrame,
    path: Path,
    lang: str = "pt",
    size: tuple[int, int] = (128, 128),
    max_seeds: int | None = None,
    log: Callable[[str], None] | None = print,
) -> Path | None:
    L = LABELS[lang]
    w, h = size
    sub = df[(df["width"] == w) & (df["height"] == h)]
    if sub.empty:
        return None
    algos = ordered_algorithms(sub)
    fig, axes = plt.subplots(1, len(algos), figsize=(FULL_WIDTH_IN, FULL_WIDTH_IN / len(algos) + 0.6),
                             squeeze=False)
    image = None
    for ax, algo in zip(axes[0], algos, strict=True):
        rows = sub[sub["algorithm"] == algo]
        cid = rows["config_id"].iloc[0]
        seeds = sorted(rows["seed"].unique())[:max_seeds] if max_seeds else sorted(rows["seed"].unique())
        if log:
            log(f"  density: regenerating {len(seeds)} {algo} maps at {w}x{h}...")
        dens = mean_density(algo, cid, w, h, seeds)
        image = ax.imshow(dens, cmap=SEQUENTIAL, vmin=0, vmax=1, interpolation="nearest")
        ax.set_title(f"{L.get(algo, algo)} (n = {len(seeds)})", color=INK)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.grid(False)
        for spine in ax.spines.values():
            spine.set_visible(False)
    cbar = fig.colorbar(image, ax=axes[0].tolist(), orientation="horizontal", fraction=0.05, pad=0.04, aspect=40)
    cbar.set_label(L["density"])
    cbar.outline.set_visible(False)
    return _save(fig, path)


def _heatmap(ax: plt.Axes, matrix: pd.DataFrame, vmin: float, vmax: float, fmt: str) -> plt.cm.ScalarMappable:
    image = ax.imshow(matrix.to_numpy(float), cmap=SEQUENTIAL, vmin=vmin, vmax=vmax, aspect="auto")
    ax.set_xticks(range(matrix.shape[1]), [str(c) for c in matrix.columns])
    ax.set_yticks(range(matrix.shape[0]), [str(r) for r in matrix.index])
    ax.grid(False)
    for spine in ax.spines.values():
        spine.set_visible(False)
    span = vmax - vmin or 1.0
    for i in range(matrix.shape[0]):
        for j in range(matrix.shape[1]):
            v = matrix.iat[i, j]
            if pd.isna(v):
                continue
            text_color = "white" if (v - vmin) / span > 0.55 else INK
            ax.text(j, i, fmt.format(v), ha="center", va="center", fontsize=8, color=text_color)
    return image


def fig_sensitivity(df: pd.DataFrame, path: Path, lang: str = "pt") -> Path | None:
    L = LABELS[lang]
    params = df["config_id"].map(parse_config_id)
    df = df.assign(_p=params)
    specs = [
        ("ca", "fill_prob", "iterations"),
        ("bsp", "min_leaf_size", "max_depth"),
    ]
    specs = [s for s in specs if (df["algorithm"] == s[0]).any()]
    if not specs:
        return None
    matrices = []
    for algo, px, py in specs:
        sub = df[df["algorithm"] == algo]
        sub = sub.assign(
            px=sub["_p"].map(lambda p, k=px: float(p[k])),
            py=sub["_p"].map(lambda p, k=py: float(p[k])),
        )
        grouped = sub.groupby(["py", "px"])
        valid = grouped["valid"].mean().unstack() * 100
        floor = grouped["floor_ratio"].mean().unstack()
        for m in (valid, floor):
            m.columns = [f"{c:g}" for c in m.columns]
            m.index = [f"{i:g}" for i in m.index]
        matrices.append((algo, px, py, valid, floor))

    fmin = min(float(m[4].min().min()) for m in matrices)
    fmax = max(float(m[4].max().max()) for m in matrices)
    fig, axes = plt.subplots(len(matrices), 2, figsize=(FULL_WIDTH_IN, 2.6 * len(matrices)), squeeze=False)
    for r, (algo, px, py, valid, floor) in enumerate(matrices):
        im_v = _heatmap(axes[r][0], valid, 0, 100, "{:.1f}")
        im_f = _heatmap(axes[r][1], floor, fmin, fmax, "{:.3f}")
        for c, title in enumerate((L["validity"], L["mean_floor_ratio"])):
            ax = axes[r][c]
            ax.set_title(f"{L.get(algo, algo)}: {title}", color=INK)
            ax.set_xlabel(L[px])
            ax.set_ylabel(L[py])
        for ax, im in ((axes[r][0], im_v), (axes[r][1], im_f)):
            cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
            cb.outline.set_visible(False)
            cb.ax.tick_params(labelsize=7)
    fig.tight_layout()
    return _save(fig, path)


@dataclass(frozen=True)
class SampleSpec:
    algorithm: str
    config_id: str


def fig_sample_panel(
    specs: Sequence[SampleSpec],
    size: tuple[int, int],
    seeds: Sequence[int],
    path: Path,
    lang: str = "pt",
    tile_px: int = 4,
) -> Path:
    """Grid of sample maps (one row per algorithm) with start, end and BFS path."""
    L = LABELS[lang]
    w, h = size
    rows, cols = len(specs), len(seeds)
    left_in, gap_in, title_in, legend_in = 0.3, 0.06, 0.22, 0.35
    ax_w = (FULL_WIDTH_IN - left_in - gap_in * (cols - 1)) / cols
    ax_h = ax_w * h / w
    fig_h = rows * (ax_h + title_in) + legend_in
    fig, axes = plt.subplots(rows, cols, figsize=(FULL_WIDTH_IN, fig_h), squeeze=False)
    fig.subplots_adjust(
        left=left_in / FULL_WIDTH_IN,
        right=1.0,
        top=1 - title_in / fig_h,
        bottom=legend_in / fig_h,
        wspace=gap_in / ax_w,
        hspace=title_in / ax_h,
    )
    for r, spec in enumerate(specs):
        gen = generator_from_id(spec.algorithm, spec.config_id)
        for c, seed in enumerate(seeds):
            grid = gen.generate(w, h, int(seed))
            ends = find_endpoints(grid)
            start = end = None
            path_cells = None
            if ends:
                start, end = ends
                path_cells = shortest_path(grid, start, end)
            status = L["valid"] if path_cells else L["invalid"]
            img = render_image(grid, tile_px, start, end, path_cells)
            ax = axes[r][c]
            ax.imshow(np.asarray(img), interpolation="nearest")
            ax.set_xticks([])
            ax.set_yticks([])
            ax.grid(False)
            for spine in ax.spines.values():
                spine.set_visible(False)
            ax.set_title(f"{L['seed']} {seed} · {status}", fontsize=7.5, color=INK_SECONDARY, pad=3)
            if c == 0:
                ax.set_ylabel(L.get(spec.algorithm, spec.algorithm), fontsize=9, color=INK, labelpad=6)

    def rgb(color: tuple[int, int, int]) -> tuple[float, float, float]:
        return tuple(v / 255 for v in color)  # type: ignore[return-value]

    handles = [
        Patch(facecolor=rgb(WALL_COLOR), label=L["wall"]),
        Patch(facecolor=rgb(FLOOR_COLOR), edgecolor=AXIS, label=L["floor"]),
        Patch(facecolor=rgb(START_COLOR), label=L["start"]),
        Patch(facecolor=rgb(END_COLOR), label=L["end"]),
        Patch(facecolor=rgb(PATH_COLOR), label=L["path"]),
    ]
    fig.legend(handles=handles, loc="lower center", ncols=len(handles), bbox_to_anchor=(0.5, 0.0))
    return _save(fig, path)


# --- orchestration ------------------------------------------------------------


def build_report(
    raw_dir: str | Path = "results/raw",
    figures_dir: str | Path = "results/figures",
    tables_dir: str | Path = "results/tables",
    lang: str = "pt",
    density_seeds: int | None = None,
    sample_seeds: Sequence[int] = (0, 1, 2, 3),
    log: Callable[[str], None] | None = print,
) -> list[Path]:
    """Build every table and figure that the available CSVs allow."""
    raw, figs, tabs = Path(raw_dir), Path(figures_dir), Path(tables_dir)
    apply_style()
    written: list[Path] = []

    main = load_csv(raw / "main.csv")
    cleanup = load_csv(raw / "cleanup.csv")
    sensitivity = load_csv(raw / "sensitivity.csv")
    if main is None and cleanup is None and sensitivity is None:
        raise FileNotFoundError(f"no experiment CSVs found in {raw}; run scripts/run_experiments.py first")

    frames = [d for d in (main, cleanup) if d is not None]
    comparison = pd.concat(frames, ignore_index=True) if frames else None

    if comparison is not None:
        if log:
            log("tables: summary, validity, statistical tests")
        written += export_table(summary_table(comparison), tabs, "summary")
        written += export_table(validity_table(comparison), tabs, "validity")
        written += export_table(comparison_tests(comparison), tabs, "tests_mann_whitney")
        written += export_table(validity_tests(comparison), tabs, "tests_fisher_validity")
        written += export_table(wilcoxon_paired_tests(comparison), tabs, "tests_wilcoxon_paired")
        written += export_table(mcnemar_validity_tests(comparison), tabs, "tests_mcnemar_validity")

        if log:
            log("figures 1-4: time, scaling, validity, floor_ratio")
        written.append(fig_time_boxplot(comparison, figs / "fig1_gen_time_boxplot.png", lang))
        written.append(fig_time_scaling(comparison, figs / "fig2_time_scaling.png", lang))
        written.append(fig_validity(comparison, figs / "fig3_validity.png", lang))
        written.append(fig_floor_ratio_hist(comparison, figs / "fig4_floor_ratio_hist.png", lang))

        if log:
            log("figure 5: mean floor density heat map (regenerates maps)")
        density_source = main if main is not None else comparison
        p = fig_density_heatmap(density_source, figs / "fig5_density_heatmap.png", lang,
                                max_seeds=density_seeds, log=log)
        if p:
            written.append(p)
        elif log:
            log("  skipped: no 128x128 maps in the CSV")

        sample_df = main if main is not None else comparison
        specs = [
            SampleSpec(a, sample_df.loc[sample_df["algorithm"] == a, "config_id"].iloc[0])
            for a in ordered_algorithms(sample_df)
        ]
        sizes = sample_df[["width", "height"]].drop_duplicates()
        size = (128, 128) if ((sizes["width"] == 128) & (sizes["height"] == 128)).any() else tuple(sizes.iloc[0])
        if log:
            log("figure 7: sample panel")
        written.append(fig_sample_panel(specs, size, sample_seeds, figs / "fig7_samples.png", lang))

    if sensitivity is not None:
        if log:
            log("figure 6 + table: sensitivity")
        written += export_table(sensitivity_table(sensitivity), tabs, "sensitivity")
        p = fig_sensitivity(sensitivity, figs / "fig6_sensitivity.png", lang)
        if p:
            written.append(p)
    elif log:
        log("figure 6 skipped: sensitivity.csv not found")

    return written
