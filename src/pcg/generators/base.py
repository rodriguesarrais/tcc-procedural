"""Common generator interface.

Algorithm parameters live in a frozen config dataclass passed to the
constructor; ``generate`` receives only the grid size and the seed. Every
generator draws from its own ``random.Random(seed)``, never from the global
``random`` module.
"""

from __future__ import annotations

from dataclasses import fields, is_dataclass
from typing import Any, Protocol, runtime_checkable

from pcg.grid import Grid


@runtime_checkable
class Generator(Protocol):
    name: str

    def generate(self, width: int, height: int, seed: int) -> Grid: ...


def _format_value(value: Any) -> str:
    if isinstance(value, tuple):
        return ":".join(_format_value(v) for v in value)
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


def config_id(config: Any) -> str:
    """Stable, human-readable id for a config, e.g. ``fill_prob=0.45;iterations=5``."""
    if not is_dataclass(config):
        raise TypeError(f"expected a config dataclass, got {type(config).__name__}")
    return ";".join(f"{f.name}={_format_value(getattr(config, f.name))}" for f in fields(config))


def short_config_label(config: Any) -> str:
    """Only the parameters that differ from the config class defaults, or ``default``."""
    defaults = type(config)()
    parts = [
        f"{f.name}={_format_value(getattr(config, f.name))}"
        for f in fields(config)
        if getattr(config, f.name) != getattr(defaults, f.name)
    ]
    return ";".join(parts) or "default"


def parse_config_id(value: str) -> dict[str, str]:
    """Inverse of :func:`config_id` (values are returned as strings)."""
    if not value or value == "default":
        return {}
    return dict(part.split("=", 1) for part in value.split(";"))


def config_from_id(config_cls: type, value: str) -> Any:
    """Rebuild a config dataclass from its :func:`config_id` string.

    Each value is converted with the type of the field's default value.
    """
    defaults = config_cls()
    kwargs: dict[str, Any] = {}
    for name, raw in parse_config_id(value).items():
        default = getattr(defaults, name)
        if isinstance(default, tuple):
            kwargs[name] = tuple(type(d)(v) for d, v in zip(default, raw.split(":"), strict=True))
        else:
            kwargs[name] = type(default)(raw)
    return config_cls(**kwargs)
