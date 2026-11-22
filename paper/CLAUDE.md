# CLAUDE.md — paper/

The TCC article (iCEV 2026.2, abnTeX2) that reports the experiments in this repo.
Author: Eric Rodrigues Arrais. Advisor: Samuel Vinícius Pereira de Oliveira.
Title: "Comparação entre Autômatos Celulares e BSP aplicados à geração procedural de fases 2D"
(no subtitle; changed 2026-11-22 from "Geração procedural de masmorras 2D: uma análise
comparativa entre Autômatos Celulares e Binary Space Partitioning quanto à eficiência,
conectividade e distribuição espacial").

## Files

- `main.tex`: the whole article in one file (v2, with the advisor's feedback applied).
  There are no `\input`/`\include` files. Keep it that way unless the user asks.
- `referencias.bib`: rebuilt on 2026-11-22 from the reference list of the previously
  compiled PDF (23 entries). `kerby2014`, `mcnemar1947` and `wilcoxon1945` were not in that
  PDF and were filled from known bibliographic data; the user must check them. Entries
  shown as "et al." use `and others`. Keys used by `main.tex`:
  cliff1993 cormen2012 fuchs1980 gardner1970 gellel2020 green2019 hendrikx2013 holm1979
  johnson2010 karth2022 kerby2014 liu2021 mann1947 matsumoto1998 mcnemar1947 niemann2015
  romano2006 salinas2024 shaker2016 smith2010 summerville2018 todd2023 togelius2011
  vanderlinden2014 wilcoxon1945 wilson1927.
- `imagens/`: `logo-icev.png` (copy from `data/template/2026/artigo-cientifico-tcc/imagens/`)
  and `fig2_time_scaling`, `fig3_validity`, `fig4_floor_ratio_hist`,
  `fig5_density_heatmap`, `fig6_sensitivity`, `fig7_samples` (copy from
  `results/figures/` after `scripts/make_figures.py`). `fig1` is not used.
- The iCEV template is in `data/template/2026/artigo-cientifico-tcc/` (reference only;
  `data/` is git-ignored). The TCC manual is `data/template/2026/Manual-do-TCC-2026.pdf`.

## Writing rules

- Article text in Brazilian Portuguese, academic register, ABNT (NBR 10520:2023
  citations via the `\abntrefinfo` patch in the preamble). Code, comments and this file
  stay in English.
- Plain, direct sentences. No metaphors, no filler, no promotional adjectives.
- Every number in the text must come from the CSVs in `results/` or from a script output.
  Recompute; never copy a number from the old text. If a value cannot be computed yet,
  use `\pendente{...}` (prints red). Before calling the article done, `grep -n pendente`
  must return only the macro definition.
- Resumo and abstract: one paragraph each, **at most 250 words** (advisor's limit; the
  manual allows 150–500). Recount after any change. The text sits between
  `%RESUMO-INICIO`/`%RESUMO-FIM` and `%ABSTRACT-INICIO`/`%ABSTRACT-FIM`.
- Numbers repeat in many places: resumo, abstract, Resultados, Discussão (H1–H3),
  "Comparação com os trabalhos relacionados", "Relação entre os resultados", Limitações
  and Considerações finais. When a value changes, grep for the old value and fix all of
  them.
- Results section reports; Discussion only interprets. Do not move measurements back into
  the Discussion.
- BSP growth: say "na faixa testada, com parâmetros fixos". Three grid sizes do not
  support a growth order; never call it "sublinear" without that qualifier.
- Do not change the experimental protocol described in Metodologia without checking the
  code; the text must match what `src/pcg/` does (see the root `CLAUDE.md`).

## Statistics the text promises (Metodologia, "Métricas e tratamento estatístico")

- Independent pairs (CA × BSP, CA com limpeza × BSP): two-sided Mann-Whitney + Cliff's
  delta (Romano et al. thresholds); Fisher's exact test for validity.
- Paired by seed (CA × CA com limpeza): two-sided Wilcoxon signed-rank, zero differences
  dropped, effect size r = (S+ − S−)/(S+ + S−) with differences = cleanup − CA (Kerby
  2014); exact McNemar on the discordant validity pairs.
- Holm in four separate families: 54 Mann-Whitney (9 metrics × 3 sizes × 2 pairs),
  27 Wilcoxon, 6 Fisher, 3 McNemar. Alpha 5%.
- The 9 metrics are `TEST_METRICS` in `src/pcg/experiments/report.py`.

**Gap in the code:** `report.py` today runs Mann-Whitney and Fisher on *every* pair,
including CA × CA com limpeza, with one Holm family each. It has no Wilcoxon and no
McNemar. To match the text, change `comparison_tests`/`validity_tests` to skip the
`ca`/`ca_cleanup` pair, add paired Wilcoxon and exact McNemar tables
(`tests_wilcoxon_paired`, `tests_mcnemar_validity`), pair rows by `seed`, and add tests in
`tests/test_report.py`. Analysis code may use SciPy; generator code may not.

**Missing scripts:** the text cites `scripts/pair_connectivity.py` (P_par, Equação
`eq:par`: sum of squared component sizes / |F|², regenerating the main-experiment maps
from seeds, outside the timed interval) and `scripts/profile_bsp.py` (BSP time split into
carving vs. tree/rooms/corridor pairing, plus counts of cells and rectangle rows carved,
1,000 seeds per size). Neither exists in `scripts/`. Ask the user whether they exist
elsewhere before writing them; if writing them, follow the root `CLAUDE.md` rules and do
not touch the generators' behaviour.

## Current task (handoff from 2026-11-19)

The experiments are being re-run on the user's current computer. All time-dependent
numbers and the "Ambiente experimental" subsection must be updated from the new data.
Validity and space numbers only change if the seeds or the code changed.

1. Get data: `results/raw/` (main, sensitivity, cleanup CSVs and `environment.json`).
   If empty, ask the user to run the experiments or send the results. Do not invent data.
2. "Ambiente experimental": replace CPU, RAM, OS/kernel, CPython version, commit, run dates
   with `environment.json` and `git log`. The old text says Intel Core i5-13420H, Linux,
   CPython 3.12.14, commit `a53a552`, 6–7 Oct 2026.
3. BSP profile: ask the user if `profile_bsp.py` ran on the same new machine.
   - Yes: delete the "executada em máquina diferente…" caveat and its `\pendente`, the
     caveat paragraph at the start of "Perfil do tempo do BSP", and the profile part of
     Limitação 1. Profile ms can then be compared with the time table.
   - No: keep the caveat and fill the `\pendente` with that machine's data.
4. Recompute and replace: time table (mean, SD, median, 95% CI), CA/BSP ratios (old 37,
   43, 94×), log-log slopes (old 0.99 CA, 1.00 CA com limpeza, 0.66 BSP), BSP growth
   between sizes (old 3.4 and 1.8), cleanup overhead (old 14/16/17%), sensitivity times
   (old 26.4/43.1/59.6 ms; BSP 0.46–2.74 ms), validity (old CA 66.4–67.7%), regions,
   largest region, P_par, floor ratio, CV, dead ends, path length and straightness,
   sensitivity table values, BSP profile fractions and ratios. The CA–BSP comparison in
   Discussão uses "40 a 110 vezes" for CA com limpeza × BSP: recompute it too.
5. Run Wilcoxon and McNemar on real data; fill the red `\pendente` in "Distribuição do
   espaço navegável" (r and p_Holm) and adjust the "a limpeza reduz pouco o chão" wording
   if the effect size says otherwise. Old McNemar counts: 323, 336, 331 discordant pairs,
   none the other way.
6. Re-check H1–H3 are still confirmed; adjust thresholds in the text if needed.
7. Re-check the profile-based explanation of BSP growth (old: cells written ×3.2, rows
   carved ×1.9 from 128 to 256) and the identical-map cases in sensitivity
   (d_max = 4 with any L_min; L_min = 16 with d_max 6 and 8).
8. Recount resumo and abstract words (≤ 250).
9. Give the user a list of every change (section + old → new value).

## Related-work sources (read 2026-11-22 from the full PDFs)

- Niemann (2015): Table 4 (p. 7, space partitioning) and Table 5 (p. 12, CA) are now
  cited in "Comparação com os trabalhos relacionados", with agreements and the three points
  the results qualify. The `% TODO (autor)` was resolved.
- Salinas (2024): checked in the full text. No time is measured; cost is only a
  qualitative remark (p. 35 CA, p. 37 BSP). Its connectivity metric drops regions smaller
  than 20% of the largest (p. 25); CA ~0.995 vs BSP 1 (p. 31); CA best overall (p. 32).
- Introdução says the exploratory search was in October 2026. Keep unless the user redoes it.
- Discussão H2: "BSP should grow close to linear on much larger grids" is an expectation,
  marked as untested. Keep it marked.

## Compiling

- Target is the user's self-hosted Overleaf (pdflatex + bibtex). It has no abnTeX2: the
  project root needs `abntex2.cls`, `abntex2cite.sty`, `abntex2abrev.sty`,
  `abntex2-alf.bst` (from github.com/abntex/abntex2) or `tlmgr install abntex2`. `babel`
  Portuguese, `memoir` and `bookmark` may also be missing.
- Locally (Windows), check first: `pdflatex --version` and `kpsewhich abntex2.cls`. If
  available: `pdflatex main && bibtex main && pdflatex main && pdflatex main` inside
  `paper/`. Read the `.log` for undefined references/citations and overfull boxes.
- A PDF built without Portuguese `babel` is only a preview; the final PDF comes from
  Overleaf.
- LaTeX build files (`*.aux *.log *.bbl *.blg *.out *.toc *.pdf`) are not versioned.
