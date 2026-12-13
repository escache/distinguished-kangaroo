"""CUDA backends — stubs until cuda/ctheory_modules/<id> is implemented.

Each module gets its own CUDA directory. Status is reported so the package
build can track progress without pretending device code exists yet.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .base import BackendName

_REPO = Path(__file__).resolve().parents[2]


def _cuda_ready(module_id: str) -> bool:
    """True when a built shared library / marker exists for the module."""
    marker = _REPO / "cuda" / "ctheory_modules" / module_id / ".ready"
    if marker.is_file():
        return True
    # Explicit opt-in once kernels ship.
    return os.environ.get(f"CTHEORY_CUDA_{module_id.upper()}", "0") == "1"


class CudaHerdStepBackend:
    name = "herd_step"
    backend: BackendName = "cuda"

    def available(self) -> bool:
        return _cuda_ready("herd_step")

    def describe(self) -> dict[str, Any]:
        return {
            "module": self.name,
            "backend": self.backend,
            "impl": "cuda/ctheory_modules/herd_step/",
            "available": self.available(),
            "role": "CUDA port of Rust KangarooHerd::step",
            "status": "stub" if not self.available() else "ready",
        }


class CudaD1SearchBackend:
    name = "d1_search"
    backend: BackendName = "cuda"

    def available(self) -> bool:
        return _cuda_ready("d1_search")

    def describe(self) -> dict[str, Any]:
        return {
            "module": self.name,
            "backend": self.backend,
            "impl": "cuda/ctheory_modules/d1_search/",
            "available": self.available(),
            "role": "CUDA D1 kangaroo over HuntSlot",
            "status": "stub" if not self.available() else "ready",
        }
