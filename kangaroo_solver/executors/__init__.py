"""GPU-first kangaroo executors for C-Theory HuntSlots.

Production path: PSCKangaroo / RCKangaroo on NVIDIA GPU.
CPU (``kangaroo_fast`` Rust / pure Python) is smoke/local only — never the
#135/#140 production executor.
"""

from __future__ import annotations

import math
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Protocol

from ..ctheory_stack.hunt_slot import HuntSlot
from ..fast_ec import native_available

GpuSolver = Literal["psckangaroo", "rckangaroo"]
ExecutorKind = Literal["gpu", "rust_cpu_smoke", "python_cpu_smoke", "bsgs", "direct"]

# PSC is the faster GPU fork (concurrent mode); prefer it when present.
DEFAULT_GPU_SOLVER: GpuSolver = "psckangaroo"


@dataclass(frozen=True)
class GpuJob:
    """One GPU kangaroo invocation for a HuntSlot."""

    slot: HuntSlot
    solver: GpuSolver
    config_path: Path
    command: str
    dp_bits: int
    range_bits: int
    gpu_index: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "executor": "gpu",
            "solver": self.solver,
            "config": str(self.config_path),
            "command": self.command,
            "dp_bits": self.dp_bits,
            "range_bits": self.range_bits,
            "gpu": self.gpu_index,
            "slot_id": self.slot.id,
            "r2": self.slot.r2,
            "ops_bits": self.slot.ops_bits,
            "width_bits": self.slot.width_bits,
        }


@dataclass(frozen=True)
class ExecutorChoice:
    kind: ExecutorKind
    solver: GpuSolver | None
    reason: str
    production: bool


def bit_range(lo: int, hi: int) -> int:
    width = hi - lo + 1
    if width <= 1:
        return 1
    return max(32, min(170, int(math.ceil(math.log2(width)))))


def dp_bits_for(bits: int, solver: GpuSolver) -> int:
    max_dp = 60 if solver == "psckangaroo" else 24
    return max(14, min(max_dp, bits // 4))


def gpu_solver_available(solver: GpuSolver = DEFAULT_GPU_SOLVER) -> bool:
    return shutil.which(solver) is not None


def prefer_gpu_solver() -> GpuSolver:
    """Pick the fastest available GPU solver (PSC > RC)."""
    if gpu_solver_available("psckangaroo"):
        return "psckangaroo"
    if gpu_solver_available("rckangaroo"):
        return "rckangaroo"
    # Default preference even if not on PATH yet (export/plan still valid).
    env = os.environ.get("KANGAROO_GPU_SOLVER", DEFAULT_GPU_SOLVER).lower()
    if env in {"psckangaroo", "rckangaroo"}:
        return env  # type: ignore[return-value]
    return DEFAULT_GPU_SOLVER


def recommend_executor(
    slot: HuntSlot,
    *,
    force_gpu: bool = True,
    allow_cpu_smoke: bool = False,
) -> ExecutorChoice:
    """
    GPU-first selection.

    * Production #135/#140 D1 slots → GPU (PSC/RC)
    * Width 1 → direct verify
    * Tiny windows (≤40 bits) → BSGS only if CPU smoke allowed
    * Rust/Python CPU → local smoke only (never default production)
    """
    if slot.width <= 1:
        return ExecutorChoice("direct", None, "single-key interval", production=True)

    if force_gpu or slot.width_bits >= 40:
        solver = prefer_gpu_solver()
        return ExecutorChoice(
            "gpu",
            solver,
            f"production D1 slot ~2^{slot.ops_bits} → {solver}",
            production=True,
        )

    if allow_cpu_smoke and slot.width_bits <= 40:
        return ExecutorChoice("bsgs", None, "tiny window BSGS smoke", production=False)

    if allow_cpu_smoke and native_available():
        return ExecutorChoice(
            "rust_cpu_smoke",
            None,
            "kangaroo_fast smoke only (not production throughput)",
            production=False,
        )

    if allow_cpu_smoke:
        return ExecutorChoice(
            "python_cpu_smoke",
            None,
            "pure-Python smoke only",
            production=False,
        )

    solver = prefer_gpu_solver()
    return ExecutorChoice("gpu", solver, "GPU-first default", production=True)


def build_gpu_command(
    slot: HuntSlot,
    *,
    solver: GpuSolver | None = None,
    gpu: str = "0",
    dp: int | None = None,
    ramlimit: int = 4,
    max_mult: float = 0.0,
) -> tuple[str, int, int]:
    """Return (command, dp_bits, range_bits) for PSC/RC."""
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
        parts.append(f"-ramlimit {ramlimit}")
        parts.append("-concurrent 1")
        parts.append("-wwbuffer 5")
    elif max_mult > 0:
        parts.append(f"-max {max_mult}")
    return " ".join(parts), dp_b, bits


def write_slot_config(slot: HuntSlot, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(slot.to_kangaroo_config_text())
    return path


def plan_gpu_jobs(
    slots: list[HuntSlot],
    outdir: Path,
    *,
    solver: GpuSolver | None = None,
    gpu: str = "0",
    start: int = 0,
    end: int | None = None,
) -> list[GpuJob]:
    """Materialize GPU config files + commands for a HuntPlan slice."""
    solver = solver or prefer_gpu_solver()
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    end_i = len(slots) if end is None else min(end + 1, len(slots))
    jobs: list[GpuJob] = []
    for i, slot in enumerate(slots[start:end_i], start=start):
        name = f"p{slot.puzzle}_d1_{i:04d}_r{slot.r2}_c{slot.c1}.txt"
        cfg = write_slot_config(slot, outdir / name)
        cmd, dp_b, bits = build_gpu_command(slot, solver=solver, gpu=gpu)
        jobs.append(GpuJob(
            slot=slot,
            solver=solver,
            config_path=cfg,
            command=cmd,
            dp_bits=dp_b,
            range_bits=bits,
            gpu_index=gpu,
        ))
    return jobs


class KangarooExecutor(Protocol):
    def kind(self) -> ExecutorKind: ...

    def plan(self, slots: list[HuntSlot], outdir: Path) -> list[dict[str, Any]]: ...


@dataclass
class GpuKangarooExecutor:
    """Production executor: emit PSC/RC jobs (run via vultr batch / RUN_GPU)."""

    solver: GpuSolver | None = None
    gpu: str = "0"

    def kind(self) -> ExecutorKind:
        return "gpu"

    def plan(self, slots: list[HuntSlot], outdir: Path) -> list[dict[str, Any]]:
        jobs = plan_gpu_jobs(slots, outdir, solver=self.solver, gpu=self.gpu)
        return [j.as_dict() for j in jobs]


def default_executor() -> GpuKangarooExecutor:
    return GpuKangarooExecutor(solver=prefer_gpu_solver())
