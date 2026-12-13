"""Module registry: rust base → CUDA modules → package."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .base import BackendName, ModuleBackend, require_rust_base, rust_base_available


@dataclass(frozen=True)
class ModuleSpec:
    id: str
    title: str
    port_in: str
    port_out: str
    rust_status: str
    cuda_status: str
    cuda_path: str
    notes: str = ""


MODULE_CATALOG: tuple[ModuleSpec, ...] = (
    ModuleSpec(
        id="herd_step",
        title="Batched affine kangaroo herd step",
        port_in="HerdState",
        port_out="DPHits",
        rust_status="base",
        cuda_status="stub",
        cuda_path="cuda/ctheory_modules/herd_step/",
        notes="Rust KangarooHerd is BASE; CUDA ports Montgomery batch-add",
    ),
    ModuleSpec(
        id="d1_search",
        title="Phase-3 D1 interval kangaroo",
        port_in="HuntSlot",
        port_out="KangarooResult",
        rust_status="ready",
        cuda_status="stub",
        cuda_path="cuda/ctheory_modules/d1_search/",
        notes="Uses herd_step over [d1_lo,d1_hi]",
    ),
    ModuleSpec(
        id="sigma_narrow",
        title="Tier surface Σ(N) R2/D1 narrowing",
        port_in="PuzzleTarget",
        port_out="TierSurface",
        rust_status="n/a",
        cuda_status="n/a",
        cuda_path="",
        notes="Host planner (Python)",
    ),
    ModuleSpec(
        id="hunt_slot_expand",
        title="Expand Σ → HuntSlot list",
        port_in="TierSurface",
        port_out="HuntPlan",
        rust_status="n/a",
        cuda_status="n/a",
        cuda_path="",
        notes="Host planner",
    ),
    ModuleSpec(
        id="bec_attest",
        title="Bounded ECDLP certificate",
        port_in="HuntPlan",
        port_out="BoundedECDLPCert",
        rust_status="n/a",
        cuda_status="n/a",
        cuda_path="",
        notes="Audit envelope",
    ),
    ModuleSpec(
        id="pwsk_budget",
        title="Prior-weighted slot budgets",
        port_in="HuntPlan",
        port_out="HuntPlan",
        rust_status="n/a",
        cuda_status="stub",
        cuda_path="cuda/ctheory_modules/pwsk_budget/",
        notes="Optional CUDA for large strata",
    ),
)


@dataclass
class ModuleRegistry:
    backends: dict[str, list[ModuleBackend]] = field(default_factory=dict)

    def register(self, module_id: str, backend: ModuleBackend) -> None:
        self.backends.setdefault(module_id, []).append(backend)

    def select(
        self,
        module_id: str,
        prefer: tuple[BackendName, ...] = ("cuda", "rust", "python"),
    ) -> ModuleBackend:
        opts = self.backends.get(module_id) or []
        available = [b for b in opts if b.available()]
        if not available:
            raise KeyError(f"no available backend for module {module_id!r}")
        for name in prefer:
            for b in available:
                if b.backend == name:
                    return b
        return available[0]

    def status(self) -> dict[str, Any]:
        base = require_rust_base(allow_python_fallback=True)
        return {
            "architecture": [
                "1. BASE  rust/kangaroo_fast",
                "2. MODULE ports (herd_step, d1_search, …)",
                "3. CUDA  cuda/ctheory_modules/<id>/",
                "4. PKG   packages/ctheory-kangaroo",
            ],
            "base": {
                "backend": base.name,
                "rust_available": rust_base_available(),
                "note": base.speedup_note,
            },
            "modules": [
                {
                    "id": m.id,
                    "title": m.title,
                    "rust": m.rust_status,
                    "cuda": m.cuda_status,
                    "cuda_path": m.cuda_path,
                    "registered": [b.backend for b in self.backends.get(m.id, [])],
                    "active": (
                        self.select(m.id).backend
                        if m.id in self.backends and any(
                            b.available() for b in self.backends[m.id]
                        )
                        else None
                    ),
                }
                for m in MODULE_CATALOG
            ],
        }


_REGISTRY: ModuleRegistry | None = None


def get_registry() -> ModuleRegistry:
    global _REGISTRY
    if _REGISTRY is None:
        _REGISTRY = ModuleRegistry()
        from .backends_cuda import CudaD1SearchBackend, CudaHerdStepBackend
        from .backends_rust import RustD1SearchBackend, RustHerdStepBackend

        _REGISTRY.register("herd_step", RustHerdStepBackend())
        _REGISTRY.register("herd_step", CudaHerdStepBackend())
        _REGISTRY.register("d1_search", RustD1SearchBackend())
        _REGISTRY.register("d1_search", CudaD1SearchBackend())
    return _REGISTRY
