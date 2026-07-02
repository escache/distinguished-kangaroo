"""Life-framework operational adapters — real process functions for map checkpoints."""

from __future__ import annotations

from ..registry import ProcessFn
from .init_ops import _INIT_ADAPTERS, build_init_adapter, has_init_adapter

__all__ = ["build_life_adapter", "has_life_adapter", "life_adapter_names"]


def has_life_adapter(name: str) -> bool:
    return name in _INIT_ADAPTERS


def build_life_adapter(name: str) -> ProcessFn:
    return build_init_adapter(name)


def life_adapter_names() -> list[str]:
    return sorted(_INIT_ADAPTERS)
