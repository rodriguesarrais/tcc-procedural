import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "run_all", Path(__file__).resolve().parents[1] / "scripts" / "run_all.py"
)
run_all = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(run_all)


def test_count_words_handles_latex():
    tex = "% comment line\nO CA levou 10\\% a mais, com \\textit{seeds} em $64 \\times 64$ \\cite{x}."
    # O CA levou 10% a mais, com seeds em 64 × 64 x.  -> 13 tokens: math is counted as
    # the PDF shows it, and a citation key counts as a word (errs on the safe side)
    assert run_all.count_words(tex) == 13


def test_section_between_and_missing_markers():
    tex = "a %RESUMO-INICIO uma frase curta %RESUMO-FIM b"
    assert run_all.count_words(run_all.section_between(tex, "%RESUMO-INICIO", "%RESUMO-FIM")) == 3
    with pytest.raises(ValueError):
        run_all.section_between(tex, "%ABSTRACT-INICIO", "%ABSTRACT-FIM")


def test_pending_lines_ignores_macro_definition():
    tex = "\\newcommand{\\pendente}[1]{x}\nok\nvalor \\pendente{inserir}\n"
    assert run_all.pending_lines(tex) == [3]


def test_unknown_step_is_rejected():
    with pytest.raises(SystemExit):
        run_all.main(["bogus"])
