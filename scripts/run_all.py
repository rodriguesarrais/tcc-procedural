"""Run the whole pipeline (or chosen steps) in one command.

Steps, always executed in this order:
  test         pytest
  experiments  timed experiments (main, sensitivity, cleanup) + BSP profile, then a
               timing stability check. Overwrites results/raw. Run on an idle machine:
               the article's timing numbers come from these files.
  analysis     tables and figures (make_figures.py) + pair connectivity (slow)
  paper        copy figures to paper/imagens, compile with tectonic, check the article
               (no \\pendente left, resumo/abstract <= 250 words, no undefined references)

Examples:
    uv run python scripts/run_all.py                 # test + paper (no new timings)
    uv run python scripts/run_all.py analysis paper
    uv run python scripts/run_all.py all             # everything, including timings
"""

from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper"
RAW = ROOT / "results" / "raw"
FIGURES = ["fig2_time_scaling", "fig3_validity", "fig4_floor_ratio_hist",
           "fig5_density_heatmap", "fig6_sensitivity", "fig7_samples"]
STEPS = ["test", "experiments", "analysis", "paper"]
WORD_LIMIT = 250
STABILITY_TOLERANCE = 0.02  # same maps, main vs sensitivity medians


def run(cmd: list[str], cwd: Path = ROOT) -> None:
    print(f"\n>>> {' '.join(cmd)}", flush=True)
    result = subprocess.run(cmd, cwd=cwd)
    if result.returncode != 0:
        raise SystemExit(f"step failed ({result.returncode}): {' '.join(cmd)}")


def py(script: str, *args: str) -> list[str]:
    return [sys.executable, str(ROOT / "scripts" / script), *args]


# --- checks used by the paper step (also unit-tested) --------------------------


def _math_as_text(match: re.Match[str]) -> str:
    """Render inline math roughly as the PDF shows it: $64 \\times 64$ -> '64 × 64'."""
    body = match.group(1).replace("{,}", ",").replace("\\times", " × ")
    return re.sub(r"\\[a-zA-Z]+", "", body)


def count_words(tex: str) -> int:
    """Approximate word count of a LaTeX fragment, close to a count on the PDF text."""
    text = "\n".join(line for line in tex.splitlines() if not line.lstrip().startswith("%"))
    text = re.sub(r"\\textit\{([^}]*)\}", r"\1", text)
    text = re.sub(r"\$([^$]*)\$", _math_as_text, text)
    text = text.replace("\\%", "%")
    text = re.sub(r"\\[a-zA-Z]+", "", text)
    text = text.replace("{", "").replace("}", "")
    return len(text.split())


def section_between(tex: str, start: str, end: str) -> str:
    i, j = tex.find(start), tex.find(end)
    if i < 0 or j < 0:
        raise ValueError(f"markers {start}/{end} not found")
    return tex[i + len(start):j]


def pending_lines(tex: str) -> list[int]:
    """Line numbers that still use \\pendente{...} (the macro definition is ignored)."""
    return [n for n, line in enumerate(tex.splitlines(), 1)
            if "\\pendente{" in line and "\\newcommand" not in line]


def check_article() -> list[str]:
    tex = (PAPER / "main.tex").read_text(encoding="utf-8")
    problems = []
    for name in ("RESUMO", "ABSTRACT"):
        words = count_words(section_between(tex, f"%{name}-INICIO", f"%{name}-FIM"))
        print(f"{name.lower()}: {words} words (limit {WORD_LIMIT})")
        if words > WORD_LIMIT:
            problems.append(f"{name.lower()} has {words} words")
    pend = pending_lines(tex)
    if pend:
        problems.append(f"\\pendente still used on lines {pend}")
    return problems


# --- steps ----------------------------------------------------------------------


def step_test() -> None:
    run([sys.executable, "-m", "pytest", "-q"])


def stability_check() -> None:
    import pandas as pd

    main = pd.read_csv(RAW / "main.csv")
    sens = pd.read_csv(RAW / "sensitivity.csv")
    for algo in ("ca", "bsp"):
        cid = main.loc[main.algorithm == algo, "config_id"].iloc[0]
        a = main[(main.algorithm == algo) & (main.width == 128) & (main.seed < 500)]
        b = sens[(sens.algorithm == algo) & (sens.config_id == cid)]
        if a.empty or b.empty:
            continue
        ratio = b.gen_time_ms.median() / a.gen_time_ms.median()
        status = "ok" if abs(ratio - 1) <= STABILITY_TOLERANCE else "UNSTABLE"
        print(f"stability {algo} 128x128 seeds 0-499: main {a.gen_time_ms.median():.3f} ms, "
              f"sensitivity {b.gen_time_ms.median():.3f} ms, ratio {ratio:.3f} -> {status}")
        if status != "ok":
            print("  the machine was not stable during the run; re-run on an idle machine")


def step_experiments() -> None:
    print("\nTimed experiments: keep the machine idle until they finish (about 15-20 min).")
    run(py("run_experiments.py", "--experiment", "all"))
    run(py("profile_bsp.py"))
    stability_check()


def step_analysis() -> None:
    for name in ("main.csv", "sensitivity.csv", "cleanup.csv"):
        if not (RAW / name).exists():
            raise SystemExit(f"missing {RAW / name}: run the 'experiments' step first "
                             "(or copy results/raw from the machine that ran them)")
    run(py("make_figures.py"))
    run(py("pair_connectivity.py"))


def step_paper() -> None:
    figs = ROOT / "results" / "figures"
    dest = PAPER / "imagens"
    dest.mkdir(exist_ok=True)
    copied = 0
    for name in FIGURES:
        src = figs / f"{name}.png"
        if src.exists():
            shutil.copy2(src, dest / src.name)
            copied += 1
    print(f"\ncopied {copied} figures to {dest}" if copied else
          "\nno figures in results/figures; keeping the ones in paper/imagens")
    logo_src = ROOT / "data/template/2026/artigo-cientifico-tcc/imagens/logo-icev.png"
    if not (dest / "logo-icev.png").exists() and logo_src.exists():
        shutil.copy2(logo_src, dest / "logo-icev.png")

    problems = check_article()
    tectonic = shutil.which("tectonic")
    if tectonic:
        run([tectonic, "--keep-logs", "main.tex"], cwd=PAPER)
        log = (PAPER / "main.log").read_text(encoding="utf-8", errors="replace")
        pages = re.search(r"Output written on \S+ \((\d+) pages", log)
        print(f"PDF: paper/main.pdf ({pages.group(1) if pages else '?'} pages)")
        if re.search(r"undefined", log, re.IGNORECASE):
            problems.append("undefined references or citations in main.log")
        for width in re.findall(r"Overfull \\hbox \(([\d.]+)pt too wide\)", log):
            if float(width) > 1.0:
                problems.append(f"overfull hbox of {width}pt in main.log")
    else:
        print("tectonic not found: skipping compilation (install it or use Overleaf)")
    if problems:
        print("\nPROBLEMS:\n  " + "\n  ".join(problems))
        raise SystemExit(1)
    print("\narticle checks passed")


ACTIONS = {"test": step_test, "experiments": step_experiments,
           "analysis": step_analysis, "paper": step_paper}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("steps", nargs="*", choices=[*STEPS, "all"], metavar="STEP",
                        help=f"steps to run: {', '.join(STEPS)} or all (default: test paper)")
    args = parser.parse_args(argv)
    chosen = set(args.steps or ["test", "paper"])
    if "all" in chosen:
        chosen = set(STEPS)
    for step in STEPS:
        if step in chosen:
            print(f"\n=== {step} ===", flush=True)
            ACTIONS[step]()
    print("\ndone:", ", ".join(s for s in STEPS if s in chosen))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
