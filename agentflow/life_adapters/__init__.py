"""Life-framework operational adapters — real process functions for map checkpoints."""

from __future__ import annotations

from ..registry import ProcessFn
from .init_ops import _INIT_ADAPTERS, build_init_adapter
from .security_ops import _SECURITY_ADAPTERS, build_security_adapter

_ALL_ADAPTERS: dict[str, ProcessFn] = {**_INIT_ADAPTERS, **_SECURITY_ADAPTERS}

__all__ = ["build_life_adapter", "has_life_adapter", "life_adapter_names"]


def has_life_adapter(name: str) -> bool:
    return name in _ALL_ADAPTERS


def build_life_adapter(name: str) -> ProcessFn:
    if name in _SECURITY_ADAPTERS:
        return build_security_adapter(name)
    return build_init_adapter(name)


def life_adapter_names() -> list[str]:
    return sorted(_ALL_ADAPTERS)
