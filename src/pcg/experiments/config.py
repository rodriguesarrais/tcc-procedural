"""Experiment definitions (section 7.2 of the plan)."""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import product
from typing import Any

from pcg.generators import (
    BSPConfig,
    CellularConfig,
    Generator,
    config_id,
    make_generator,
    short_config_label,
)

Size = tuple[int, int]


def parse_size(value: str) -> Size:
    """Parse ``128`` (square) or ``160x90`` into ``(width, height)``."""
    text = value.lower().strip()
    if "x" in text:
        w, h = text.split("x", 1)
        return int(w), int(h)
    n = int(text)
    return n, n


@dataclass(frozen=True)
class GeneratorSpec:
    algorithm: str
    config: Any

    @property
    def config_id(self) -> str:
        return config_id(self.config)

    @property
    def label(self) -> str:
        return f"{self.algorithm}[{short_config_label(self.config)}]"

    def build(self) -> Generator:
        return make_generator(self.algorithm, self.config)


@dataclass(frozen=True)
class ExperimentConfig:
    name: str
    generators: tuple[GeneratorSpec, ...]
    sizes: tuple[Size, ...]
    n_seeds: int
    seed_start: int = 0
    warmup: int = 20
    description: str = field(default="", compare=False)

    @property
    def output_name(self) -> str:
        return f"{self.name}.csv"

    @property
    def seeds(self) -> range:
        return range(self.seed_start, self.seed_start + self.n_seeds)


MAIN_SIZES: tuple[Size, ...] = ((64, 64), (128, 128), (256, 256))


def main_experiment() -> ExperimentConfig:
    return ExperimentConfig(
        name="main",
        generators=(
            GeneratorSpec("ca", CellularConfig()),
            GeneratorSpec("bsp", BSPConfig()),
        ),
        sizes=MAIN_SIZES,
        n_seeds=1000,
        description="Direct comparison, default configs, seeds 0-999 for every size.",
    )


def sensitivity_experiment() -> ExperimentConfig:
    ca = tuple(
        GeneratorSpec("ca", CellularConfig(fill_prob=fp, iterations=it))
        for fp, it in product((0.40, 0.45, 0.50), (3, 5, 7))
    )
    bsp = tuple(
        GeneratorSpec("bsp", BSPConfig(min_leaf_size=leaf, max_depth=depth))
        for leaf, depth in product((6, 10, 16), (4, 6, 8))
    )
    return ExperimentConfig(
        name="sensitivity",
        generators=ca + bsp,
        sizes=((128, 128),),
        n_seeds=500,
        description="Parameter sensitivity at 128x128, seeds 0-499.",
    )


def cleanup_experiment() -> ExperimentConfig:
    return ExperimentConfig(
        name="cleanup",
        generators=(GeneratorSpec("ca_cleanup", CellularConfig()),),
        sizes=MAIN_SIZES,
        n_seeds=1000,
        description="CA + largest-component cleanup, same sizes and seeds as main.",
    )


EXPERIMENTS = {
    "main": main_experiment,
    "sensitivity": sensitivity_experiment,
    "cleanup": cleanup_experiment,
}


def get_experiment(name: str) -> ExperimentConfig:
    try:
        return EXPERIMENTS[name]()
    except KeyError:
        raise ValueError(f"unknown experiment {name!r}; choose from {sorted(EXPERIMENTS)}") from None
