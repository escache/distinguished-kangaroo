"""Rust kangaroo_fast — required base for herd stepping.

Build order for the owned stack::

    1. BASE   — this module (``rust/kangaroo_fast``, ~40–50× Python)
    2. MODULE — ports registered in :mod:`kangaroo_solver.runtime.modules`
    3. CUDA   — ``cuda/ctheory_modules/<id>/``
    4. PKG    — ``packages/ctheory-kangaroo``
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from ..fast_ec import native_available, native_herd

__all__ = [
    "BackendName",
    "BackendInfo",
    "ModuleBackend",
    "rust_base_available",
    "require_rust_base",
    "create_rust_herd",
]

BackendName = Literal["rust", "cuda", "python", "external_psc_rc"]


@dataclass(frozen=True)
class BackendInfo:
    name: BackendName
    available: bool
    role: str
    speedup_note: str


def rust_base_available() -> bool:
    """True when the ``kangaroo_fast`` extension imported successfully."""
    return native_available()


def require_rust_base(*, allow_python_fallback: bool = False) -> BackendInfo:
    """Resolve the herd-step base backend.

    Default: Rust only.  Pass ``allow_python_fallback=True`` or set
    ``KANGAROO_ALLOW_PYTHON=1`` when the extension is unavailable.
    """
    env_allow = os.environ.get("KANGAROO_ALLOW_PYTHON", "0") == "1"
    if rust_base_available():
        return BackendInfo(
            name="rust",
            available=True,
            role="base",
            speedup_note="kangaroo_fast batched affine herd (~40–50× Python)",
        )
    if allow_python_fallback or env_allow:
        return BackendInfo(
            name="python",
            available=True,
            role="fallback",
            speedup_note="pure-Python affine steps — build rust/kangaroo_fast",
        )
    raise RuntimeError(
        "Rust base kangaroo_fast is required. Build with:\n"
        "  python3 -m maturin build --release -m rust/kangaroo_fast/Cargo.toml\n"
        "  python3 -m pip install rust/target/wheels/kangaroo_fast-*.whl\n"
        "Or set KANGAROO_ALLOW_PYTHON=1 for a slow fallback."
    )


def create_rust_herd(
    points: list[tuple[int, int] | None],
    distances: list[int],
    jumps: tuple[int, ...],
    jump_points: tuple[tuple[int, int] | None, ...],
    dp_bits: int,
    herd_tag: int,
    use_negation: bool = True,
) -> Any:
    """Construct a ``KangarooHerd`` from the Rust base (raises if missing)."""
    require_rust_base()
    herd = native_herd(
        points, distances, jumps, jump_points, dp_bits, herd_tag, use_negation,
    )
    if herd is None:
        raise RuntimeError("native_herd returned None despite rust_base_available()")
    return herd


class ModuleBackend(Protocol):
    """Port every kangaroo / C-Theory capability must implement."""

    name: str
    backend: BackendName

    def available(self) -> bool: ...

    def describe(self) -> dict[str, Any]: ...
