"""Honest GPU cost estimates for C-Theory D1 kangaroo slots.

Throughput (verify with `bash vultr/benchmark_gpu.sh` on the actual box):
  - 4090/5090 figures are RCKangaroo v4 turbo kernels, which exist only for
    compute capability 8.9 and 12.0. Everything else runs the generic CUDA
    kernel, where upstream recommends RCKangaroo 3.x instead.
  - A100/H100 rates are unmeasured order-of-magnitude estimates for that
    generic path; a benchmark report overrides them via `measured_gops()`.

Pricing (verify before budgeting — cloud catalogs change):
  - 4090/5090 are RunPod/Lambda rates; Vultr does not sell either card.
  - A100 SXM is Vultr's 8-GPU bare metal preemptible rate ($11.92/hr / 8).
  - Playbook applies a 2.5x completion factor, already baked into
    `d1_kangaroo_required_ops`.
"""

from __future__ import annotations

import math
from pathlib import Path

from .ctheory import d1_kangaroo_required_ops
from .gpu_bench import TURBO_CAPS, load_measured_gops

BENCHMARK_REPORT = Path("output/gpu_benchmark.json")

# name, $/hr, sustained secp256k1 ops/s, compute capability
GPU_PROFILES: tuple[tuple[str, float, float, int], ...] = (
    ("RTX 4090", 0.69, 14.5e9, 89),
    ("RTX 5090", 0.99, 19.3e9, 120),
    ("A100 SXM", 1.49, 5.0e9, 80),
    ("H100 SXM", 3.29, 8.0e9, 90),
)


def has_turbo_kernel(gpu_name: str) -> bool:
    """Whether RCKangaroo v4 ships an asm kernel for this card."""
    return any(name == gpu_name and cap in TURBO_CAPS for name, _, _, cap in GPU_PROFILES)


def measured_gops(path: Path = BENCHMARK_REPORT) -> float | None:
    """Aggregate ops/s from `vultr/benchmark_gpu.sh`, if it has been run."""
    gops = load_measured_gops(path)
    return gops * 1e9 if gops else None


def ops_per_slot(r1: int) -> int:
    return d1_kangaroo_required_ops(r1)


def estimate_slot_hours(r1: int, gops: float) -> float:
    return ops_per_slot(r1) / max(gops, 1.0) / 3600.0


def estimate_batch(
    r1_values: list[int],
    *,
    num_gpus: int = 4,
    gpu_name: str = "RTX 4090",
    ops_per_slot_list: list[int] | None = None,
) -> dict[str, float | int | str]:
    """Wall time and cost for sequential slots across parallel GPUs."""
    profile = next((p for p in GPU_PROFILES if p[0] == gpu_name), GPU_PROFILES[0])
    name, rate, gops, _cap = profile
    slots = len(r1_values)
    if not slots:
        return {"slots": 0, "gpu": name, "wall_hours": 0.0, "cost_usd": 0.0}

    if ops_per_slot_list and len(ops_per_slot_list) == slots:
        hr_per_slot = sum(ops / max(gops, 1.0) / 3600.0 for ops in ops_per_slot_list) / num_gpus
        ops_bits = math.log2(ops_per_slot_list[0]) if ops_per_slot_list[0] > 0 else 0.0
    else:
        hr_per_slot = sum(estimate_slot_hours(r1, gops) for r1 in r1_values) / num_gpus
        ops_bits = math.log2(ops_per_slot(r1_values[0])) if r1_values else 0.0
    cost = hr_per_slot * num_gpus * rate
    return {
        "slots": slots,
        "gpu": name,
        "gpus": num_gpus,
        "ops_bits_per_slot": round(ops_bits, 2),
        "wall_hours": round(hr_per_slot, 1),
        "wall_days": round(hr_per_slot / 24, 2),
        "cost_usd": round(cost, 0),
    }
