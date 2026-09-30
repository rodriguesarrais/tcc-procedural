"""Dungeon generators and a small name-based registry."""

from __future__ import annotations

from typing import Any

from pcg.generators.base import Generator, config_id, parse_config_id, short_config_label
from pcg.generators.bsp import BSPConfig, BSPGenerator
from pcg.generators.cellular import CellularAutomaton, CellularConfig
from pcg.generators.cleanup import CellularCleanup

GENERATORS: dict[str, tuple[type, type]] = {
    "ca": (CellularAutomaton, CellularConfig),
    "bsp": (BSPGenerator, BSPConfig),
    "ca_cleanup": (CellularCleanup, CellularConfig),
}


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
    "config_id",
    "make_generator",
    "parse_config_id",
    "short_config_label",
]
