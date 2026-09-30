import csv
import gc
import json
from collections import defaultdict

from pcg.experiments.config import (
    ExperimentConfig,
    GeneratorSpec,
    get_experiment,
    sensitivity_experiment,
)
from pcg.experiments.runner import CSV_COLUMNS, run_experiment, time_generation
from pcg.generators import BSPConfig, CellularConfig, make_generator, parse_config_id


def _tiny_experiment() -> ExperimentConfig:
    return ExperimentConfig(
        name="tiny",
        generators=(
            GeneratorSpec("ca", CellularConfig()),
            GeneratorSpec("bsp", BSPConfig()),
            GeneratorSpec("ca_cleanup", CellularConfig()),
        ),
        sizes=((32, 32), (48, 40)),
        n_seeds=10,
        warmup=2,
    )


def test_run_experiment_writes_valid_csv(tmp_path):
    path = run_experiment(_tiny_experiment(), tmp_path, log=None)
    with path.open(newline="") as fh:
        reader = csv.DictReader(fh)
        assert reader.fieldnames == CSV_COLUMNS
        rows = list(reader)
    assert len(rows) == 3 * 2 * 10
    for row in rows:
        assert float(row["gen_time_ms"]) > 0
        assert row["valid"] in {"True", "False"}
        assert row["invalid_reason"] in {"none", "no_floor", "disconnected"}
        assert (row["valid"] == "True") == (row["invalid_reason"] == "none")
        assert (row["path_length"] == "") == (row["valid"] == "False")
        assert 0 <= float(row["floor_ratio"]) <= 1
        assert parse_config_id(row["config_id"])
    # Same seeds for every algorithm and size.
    by_batch = defaultdict(list)
    for r in rows:
        by_batch[(r["algorithm"], r["width"])].append(int(r["seed"]))
    assert len(by_batch) == 6
    assert all(sorted(s) == list(range(10)) for s in by_batch.values())
    # BSP and ca_cleanup are valid by construction.
    assert all(r["valid"] == "True" for r in rows if r["algorithm"] in {"bsp", "ca_cleanup"})
    env = json.loads((tmp_path / "environment.json").read_text())
    assert env["tiny"]["python_version"]
    assert env["tiny"]["experiment"]["n_seeds"] == 10


def test_seed_and_size_overrides(tmp_path):
    exp = get_experiment("main")
    path = run_experiment(exp, tmp_path, seeds=range(5, 8), sizes=[(40, 40)], log=None)
    with path.open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 2 * 3
    assert {int(r["seed"]) for r in rows} == {5, 6, 7}


def test_time_generation_restores_gc():
    assert gc.isenabled()
    grid, ns = time_generation(make_generator("bsp"), 32, 32, 0)
    assert gc.isenabled()
    assert ns > 0 and grid.width == 32


def test_experiment_definitions_match_plan():
    main = get_experiment("main")
    assert [g.algorithm for g in main.generators] == ["ca", "bsp"]
    assert main.sizes == ((64, 64), (128, 128), (256, 256))
    assert main.seeds == range(1000)
    sens = sensitivity_experiment()
    assert sens.sizes == ((128, 128),) and sens.n_seeds == 500
    assert len(sens.generators) == 18
    assert len({g.config_id for g in sens.generators}) == 18
    cleanup = get_experiment("cleanup")
    assert [g.algorithm for g in cleanup.generators] == ["ca_cleanup"]


def test_config_id_round_trip():
    from pcg.generators import config_from_id, config_id, generator_from_id

    for cfg in (CellularConfig(fill_prob=0.4, iterations=7), BSPConfig(min_leaf_size=16, max_depth=4)):
        assert config_from_id(type(cfg), config_id(cfg)) == cfg
    gen = generator_from_id("bsp", config_id(BSPConfig(max_depth=4)))
    assert gen.config == BSPConfig(max_depth=4)
    assert config_from_id(CellularConfig, "default") == CellularConfig()
