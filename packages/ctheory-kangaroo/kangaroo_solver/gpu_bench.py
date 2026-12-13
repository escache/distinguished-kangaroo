"""Parse solver throughput logs and turn measured GKeys/s into #135 ETAs.

`gpu_cost.py` estimates from hardcoded per-GPU rates. This module replaces those
guesses with what a box actually does: run RCKangaroo/PSCKangaroo, parse the
speed lines, and feed the measured rate back into the same slot math.

RCKangaroo prints integer MKeys/s and runs in benchmark mode when `-pubkey` is
omitted. PSCKangaroo prints float GKeys/s and has no benchmark mode, so it needs
a real target.
"""

from __future__ import annotations

import json
import math
import re
import statistics
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .ctheory import d1_kangaroo_required_ops

SOLVERS = ("rckangaroo", "psckangaroo")

# "BENCH: Speed: 14523 MKeys/s, Err: 0, DPs: ..."
RC_SPEED_RE = re.compile(r"(?:BENCH|MAIN|GEN):\s*Speed:\s*(\d+)\s*MKeys/s")
# "  Speed: 3.31 GKeys/s | Time: 0d 00h 01m | Wave #4"
PSC_SPEED_RE = re.compile(r"Speed:\s*([\d.]+)\s*GKeys/s")
# "GPU 0: NVIDIA GeForce RTX 4090, 23.99 GB, 128 CUs, cap 8.9, PCI 1, L2 size: 73728 KB"
GPU_RE = re.compile(
    r"GPU\s+(\d+):\s+(.+?),\s+([\d.]+)\s*GB,\s+(\d+)\s*CUs,\s+cap\s+(\d+)\.(\d+)"
)
TURBO_RE = re.compile(r"GPU\s+(\d+):\s*turbo kernel is enabled")

# RCKangaroo v4 only ships turbo (asm) kernels for these compute capabilities;
# everything else falls back to the generic CUDA kernel.
TURBO_CAPS = (89, 120)

# Samples to drop before the kangaroo herd reaches steady state.
WARMUP_SAMPLES = 2


@dataclass(frozen=True)
class GpuInfo:
    index: int
    name: str
    vram_gb: float
    compute_units: int
    compute_cap: int
    turbo: bool

    @property
    def turbo_capable(self) -> bool:
        return self.compute_cap in TURBO_CAPS


@dataclass
class BenchResult:
    solver: str
    gops: float
    samples: list[float] = field(default_factory=list)
    gpus: list[GpuInfo] = field(default_factory=list)

    @property
    def gpu_count(self) -> int:
        return len(self.gpus)

    @property
    def gops_per_gpu(self) -> float:
        return self.gops / self.gpu_count if self.gpu_count else self.gops


def parse_gpus(text: str) -> list[GpuInfo]:
    """Extract GPU inventory from a solver's startup banner."""
    turbo = {int(m.group(1)) for m in TURBO_RE.finditer(text)}
    gpus = []
    for m in GPU_RE.finditer(text):
        index = int(m.group(1))
        gpus.append(
            GpuInfo(
                index=index,
                name=m.group(2).strip(),
                vram_gb=float(m.group(3)),
                compute_units=int(m.group(4)),
                compute_cap=int(m.group(5)) * 10 + int(m.group(6)),
                turbo=index in turbo,
            )
        )
    return gpus


def parse_speeds(text: str, solver: str) -> list[float]:
    """Speed samples in GKeys/s, oldest first."""
    if solver not in SOLVERS:
        raise ValueError(f"unknown solver {solver!r}, expected one of {SOLVERS}")
    if solver == "rckangaroo":
        return [int(m.group(1)) / 1000.0 for m in RC_SPEED_RE.finditer(text)]
    return [float(m.group(1)) for m in PSC_SPEED_RE.finditer(text)]


def steady_state(samples: list[float], *, warmup: int = WARMUP_SAMPLES) -> list[float]:
    """Drop warmup samples, keeping at least one."""
    trimmed = samples[warmup:]
    return trimmed if trimmed else samples[-1:]


def parse_log(text: str, solver: str) -> BenchResult:
    samples = parse_speeds(text, solver)
    if not samples:
        raise ValueError(f"no {solver} speed lines found — check the log for build/run errors")
    stable = steady_state(samples)
    return BenchResult(
        solver=solver,
        gops=statistics.median(stable),
        samples=samples,
        gpus=parse_gpus(text),
    )


def eta_hours(ops: float, gops: float) -> float:
    """Wall hours for `ops` group operations at `gops` GKeys/s."""
    if gops <= 0:
        raise ValueError("gops must be positive")
    return ops / (gops * 1e9) / 3600.0


def puzzle135_etas(gops: float, *, slot_ops: dict[str, int]) -> dict[str, dict[str, float]]:
    """Wall hours per named tier at a measured aggregate throughput."""
    return {
        name: {
            "ops_bits": round(math.log2(ops), 2),
            "wall_hours": round(eta_hours(ops, gops), 3),
        }
        for name, ops in slot_ops.items()
    }


def default_slot_ops(r1: int, *, focus_slots: int = 96) -> dict[str, int]:
    """Ops for the standard #135 tiers, keyed by tier name."""
    per_slot = d1_kangaroo_required_ops(r1)
    return {"minimal": per_slot, "focus": per_slot * focus_slots}


def report(result: BenchResult, *, slot_ops: dict[str, int] | None = None) -> dict:
    payload: dict = {
        "solver": result.solver,
        "gops_total": round(result.gops, 3),
        "gops_per_gpu": round(result.gops_per_gpu, 3),
        "gpu_count": result.gpu_count,
        "samples": result.samples,
        "gpus": [asdict(g) for g in result.gpus],
        "turbo_active": all(g.turbo for g in result.gpus) if result.gpus else False,
    }
    if slot_ops:
        payload["puzzle135"] = puzzle135_etas(result.gops, slot_ops=slot_ops)
    return payload


def write_report(payload: dict, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n")
    return path


def load_measured_gops(path: Path) -> float | None:
    """Aggregate GKeys/s from a previous benchmark, if one was recorded."""
    if not path.is_file():
        return None
    try:
        return float(json.loads(path.read_text())["gops_total"])
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        return None
