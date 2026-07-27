"""Honest GPU cost estimates for C-Theory D1 kangaroo slots.

Pricing assumptions (documented July 2026 — verify before budgeting):
  - RTX 4090 cloud: $0.69/hr per GPU (Vultr catalog; fluctuates)
  - Throughput: ~3e9 secp256k1 ops/s per GPU (order-of-magnitude)
  - Playbook uses 2.5× completion factor on top of raw √-law ops
  - export manifest uses raw ops (optimistic lower bound)
"""

from __future__ import annotations

import math

from .ctheory import d1_kangaroo_required_ops

# Typical cloud $/hr and sustained secp256k1 ops/s (order-of-magnitude).
GPU_PROFILES: tuple[tuple[str, float, float], ...] = (
    ("RTX 4090", 0.69, 3.0e9),
    ("RTX 5090", 0.99, 4.0e9),
    ("A100 SXM", 1.49, 5.0e9),
    ("H100 SXM", 3.29, 8.0e9),
)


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
    name, rate, gops = profile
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
