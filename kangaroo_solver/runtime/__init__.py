"""Runtime: Rust base + modular backends (CUDA stubs → package)."""

from __future__ import annotations

from .base import (
    BackendInfo,
    BackendName,
    ModuleBackend,
    create_rust_herd,
    require_rust_base,
    rust_base_available,
)
from .modules import MODULE_CATALOG, ModuleRegistry, ModuleSpec, get_registry

__all__ = [
    "BackendInfo",
    "BackendName",
    "MODULE_CATALOG",
    "ModuleBackend",
    "ModuleRegistry",
    "ModuleSpec",
    "create_rust_herd",
    "get_registry",
    "require_rust_base",
    "rust_base_available",
]
