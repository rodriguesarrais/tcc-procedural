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

Implemented in `report.py` (`INDEPENDENT_PAIRS`, `PAIRED_PAIRS`,
`wilcoxon_paired_tests`, `mcnemar_validity_tests`); tables `tests_wilcoxon_paired` and
`tests_mcnemar_validity`. A single Holm family of 90 tests changes no conclusion at 5%.
`scripts/pair_connectivity.py` and `scripts/profile_bsp.py` exist (logic in
`pcg.experiments.pairs` and `pcg.experiments.bsp_profile`, tested in
`tests/test_auxiliary.py`).

## Status (2026-11-22, branch `paper-final`)

Data: clean run on 2026-11-22 15:39-15:54 UTC on the user's desktop (i5-11400F, Windows 11,
CPython 3.12.13, commit `a53a552` for the generators), BSP profile right after on the same
machine. The same CA maps had medians 32.76 vs 32.80 ms in main vs sensitivity (0.1%). An
earlier run that day was discarded as unstable (medians 23% apart); the article says so in "Ambiente
experimental". **Timing numbers come only from that desktop run. Do not re-run the
experiments on another computer** unless the user asks for a full re-run. The data of
that run is versioned in `results/` and its machine is catalogued in
`results/ENVIRONMENT.md`; the user considers it final for the TCC.

Done in `main.tex`: all numbers recomputed; no `\pendente` left; board-review mandatory
fixes (Results report only, time claims qualified, conclusion contradiction fixed, seven
limitations, sensitivity table, parameter and Holm justification); verification framing
(Introdução paragraph, Caracterização, subsection "Síntese da verificação" with Quadro 1:
5 confirmed, 1 compatible, 2 qualified, 1 not observed). Resumo 246 words, abstract 234 (counted
as in the PDF, where "64 × 64" is three words; `scripts/run_all.py paper` checks this).
`make` (or `uv run python scripts/run_all.py`) runs the tests and compiles and checks the
article without touching the timing data.
Compiles with tectonic: 32 pages, no undefined references.

Still open (user):
- Check `kerby2014`, `mcnemar1947`, `wilcoxon1945`, the "Artigo 3" of `gellel2020`; add
  DOI or "Disponível em" where available; URL for `romano2006`.
- Ask the advisor: citation case (NBR 10520:2023 vs iCEV template uppercase) and the new
  framing (Quadro 1, Introdução paragraph).
- Proofreading by a Letras professional with a certificate attached (manual requirement).
- Check that "11.ª geração" renders correctly in the PDF.
- Desirable, not done: 2022-2026 peer-reviewed references, related-work subsection in the
  Referencial, test across grid sizes, title without the acronym.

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
- Locally: `tectonic --keep-logs main.tex` inside `paper/` (downloads packages on first
  run, runs bibtex itself). Read `main.log` for undefined references and overfull boxes.
  The preamble defines the `quadro` float only if abnTeX2 lacks it.
- A PDF built without Portuguese `babel` is only a preview; the final PDF comes from
  Overleaf.
- LaTeX build files (`*.aux *.log *.bbl *.blg *.out *.toc *.pdf`) are not versioned.
