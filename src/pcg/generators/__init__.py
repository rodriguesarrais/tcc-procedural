"""Dungeon generators and a small name-based registry."""

from __future__ import annotations

from typing import Any

from pcg.generators.base import (
    Generator,
    config_from_id,
    config_id,
    parse_config_id,
    short_config_label,
)
from pcg.generators.bsp import BSPConfig, BSPGenerator
from pcg.generators.cellular import CellularAutomaton, CellularConfig
from pcg.generators.cleanup import CellularCleanup

GENERATORS: dict[str, tuple[type, type]] = {
    "ca": (CellularAutomaton, CellularConfig),
    "bsp": (BSPGenerator, BSPConfig),
    "ca_cleanup": (CellularCleanup, CellularConfig),
}


def config_class(name: str) -> type:
    """Config dataclass used by the generator called ``name``."""
    try:
        return GENERATORS[name][1]
    except KeyError:
        raise ValueError(f"unknown generator {name!r}; choose from {sorted(GENERATORS)}") from None


def generator_from_id(name: str, cid: str) -> Generator:
    """Instantiate a generator from the ``algorithm``/``config_id`` columns of a CSV row."""
    return make_generator(name, config_from_id(config_class(name), cid))


def make_generator(name: str, config: Any | None = None) -> Generator:
    """Instantiate a generator by name (``ca``, ``bsp``...) with an optional config."""
    try:
        cls, config_cls = GENERATORS[name]
    except KeyError:
        raise ValueError(f"unknown generator {name!r}; choose from {sorted(GENERATORS)}") from None
    return cls(config if config is not None else config_cls())


__all__ = [
    "GENERATORS",
    "BSPConfig",
    "BSPGenerator",
    "CellularAutomaton",
    "CellularCleanup",
    "CellularConfig",
    "Generator",
    "config_class",
    "config_from_id",
    "config_id",
    "generator_from_id",
    "make_generator",
    "parse_config_id",
    "short_config_label",
]
