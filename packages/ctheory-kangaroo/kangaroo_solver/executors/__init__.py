"""Executors over the modular runtime.

Preference order for in-process search:
  1. CUDA module (when ``.ready`` / env flag)
  2. Rust kangaroo_fast BASE (~40–50×)
  3. Python fallback only if KANGAROO_ALLOW_PYTHON=1

``external_psc_rc`` is a temporary bridge for huge slots until our CUDA
``d1_search`` module ships — not the base.
"""

from __future__ import annotations

import math
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from ..ctheory_stack.hunt_slot import HuntSlot
from ..runtime import get_registry, require_rust_base, rust_base_available
from ..runtime.backends_rust import RustD1SearchBackend

GpuSolver = Literal["psckangaroo", "rckangaroo"]
ExecutorKind = Literal["cuda", "rust", "python", "external_psc_rc", "bsgs", "direct"]


@dataclass(frozen=True)
class ExecutorChoice:
    kind: ExecutorKind
    detail: str
    reason: str
    production: bool


@dataclass(frozen=True)
class GpuBridgeJob:
    """Optional external PSC/RC job (bridge only)."""

    slot: HuntSlot
    solver: GpuSolver
    config_path: Path
    command: str
    dp_bits: int
    range_bits: int
    gpu_index: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "executor": "external_psc_rc",
            "role": "bridge_until_cuda_d1_search",
            "solver": self.solver,
            "config": str(self.config_path),
            "command": self.command,
            "dp_bits": self.dp_bits,
            "range_bits": self.range_bits,
            "gpu": self.gpu_index,
            "slot_id": self.slot.id,
            "r2": self.slot.r2,
            "ops_bits": self.slot.ops_bits,
        }


def recommend_executor(
    slot: HuntSlot,
    *,
    allow_external_bridge: bool = True,
) -> ExecutorChoice:
    """Pick executor: CUDA module → Rust base → bridge/Python."""
    if slot.width <= 1:
        return ExecutorChoice("direct", "verify", "single-key interval", True)

    if slot.width_bits <= 40:
        return ExecutorChoice("bsgs", "bsgs", "tiny window", True)

    reg = get_registry()
    try:
        backend = reg.select("d1_search", prefer=("cuda", "rust"))
        if backend.backend == "cuda":
            return ExecutorChoice(
                "cuda",
                "d1_search",
                "CUDA d1_search module ready",
                production=True,
            )
        if backend.backend == "rust":
            return ExecutorChoice(
                "rust",
                "kangaroo_fast",
                "Rust base kangaroo_fast (~40–50×) via d1_search module",
                production=True,
            )
    except KeyError:
        pass

    if rust_base_available():
        return ExecutorChoice(
            "rust",
            "kangaroo_fast",
            "Rust base available",
            production=True,
        )

    if allow_external_bridge and slot.width_bits >= 44:
        solver = "psckangaroo" if shutil.which("psckangaroo") else "rckangaroo"
        return ExecutorChoice(
            "external_psc_rc",
            solver,
            "bridge only — CUDA d1_search not ready; Rust base missing",
            production=False,
        )

    require_rust_base(allow_python_fallback=True)
    return ExecutorChoice(
        "python",
        "python",
        "KANGAROO_ALLOW_PYTHON fallback",
        production=False,
    )


def run_slot_with_base(
    slot: HuntSlot,
    *,
    max_wild_steps: int | None = None,
    seed: int = 0,
) -> int | None:
    """Execute a HuntSlot on the Rust-based d1_search module (or CUDA when ready)."""
    reg = get_registry()
    backend = reg.select("d1_search", prefer=("cuda", "rust"))
    if backend.backend == "rust" and isinstance(backend, RustD1SearchBackend):
        return backend.search_d1_slot(
            slot.pubkey,
            slot.r1,
            slot.c1,
            slot.d1_lo,
            slot.d1_hi,
            max_wild_steps=max_wild_steps or slot.pwsk_budget,
            seed=seed,
        )
    # CUDA path not implemented yet — fall through to rust if registered
    rust = RustD1SearchBackend()
    if rust.available():
        return rust.search_d1_slot(
            slot.pubkey, slot.r1, slot.c1, slot.d1_lo, slot.d1_hi,
            max_wild_steps=max_wild_steps or slot.pwsk_budget, seed=seed,
        )
    raise RuntimeError("No rust/cuda d1_search backend available")


# --- external bridge helpers (temporary) ------------------------------------

def bit_range(lo: int, hi: int) -> int:
    width = hi - lo + 1
    if width <= 1:
        return 1
    return max(32, min(170, int(math.ceil(math.log2(width)))))


def dp_bits_for(bits: int, solver: GpuSolver) -> int:
    max_dp = 60 if solver == "psckangaroo" else 24
    return max(14, min(max_dp, bits // 4))


def prefer_gpu_solver() -> GpuSolver:
    env = os.environ.get("KANGAROO_GPU_SOLVER", "psckangaroo").lower()
    if env in {"psckangaroo", "rckangaroo"}:
        return env  # type: ignore[return-value]
    return "psckangaroo"


def build_gpu_command(
    slot: HuntSlot,
    *,
    solver: GpuSolver | None = None,
    gpu: str = "0",
    dp: int | None = None,
    ramlimit: int = 4,
    max_mult: float = 0.0,
) -> tuple[str, int, int]:
    solver = solver or prefer_gpu_solver()
    bits = bit_range(slot.d1_lo, slot.d1_hi)
    dp_b = dp if dp is not None else dp_bits_for(bits, solver)
    parts = [
        solver,
        f"-dp {dp_b}",
        f"-range {bits}",
        f"-start {slot.d1_lo:x}",
        f"-pubkey {slot.q_hex()}",
        f"-gpu {gpu}",
    ]
    if solver == "psckangaroo":
        parts += [f"-ramlimit {ramlimit}", "-concurrent 1", "-wwbuffer 5"]
    elif max_mult > 0:
        parts.append(f"-max {max_mult}")
    return " ".join(parts), dp_b, bits


def plan_gpu_jobs(
    slots: list[HuntSlot],
    outdir: Path,
    *,
    solver: GpuSolver | None = None,
    gpu: str = "0",
    start: int = 0,
    end: int | None = None,
) -> list[GpuBridgeJob]:
    """Materialize external bridge configs (until CUDA d1_search is ready)."""
    solver = solver or prefer_gpu_solver()
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    end_i = len(slots) if end is None else min(end + 1, len(slots))
    jobs: list[GpuBridgeJob] = []
    for i, slot in enumerate(slots[start:end_i], start=start):
        name = f"p{slot.puzzle}_d1_{i:04d}_r{slot.r2}_c{slot.c1}.txt"
        path = outdir / name
        path.write_text(slot.to_kangaroo_config_text())
        cmd, dp_b, bits = build_gpu_command(slot, solver=solver, gpu=gpu)
        jobs.append(GpuBridgeJob(
            slot=slot, solver=solver, config_path=path, command=cmd,
            dp_bits=dp_b, range_bits=bits, gpu_index=gpu,
        ))
    return jobs


# Back-compat aliases used by ctheory_stack
GpuJob = GpuBridgeJob
GpuKangarooExecutor = None  # removed — use recommend_executor / run_slot_with_base
