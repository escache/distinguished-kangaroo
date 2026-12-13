"""GPU throughput and cost estimates for C-Theory D1 kangaroo slots.

Throughput and provider pricing are separate: the RCKangaroo benchmark is a
hardware property, while a cost requires a currently rentable plan.
"""

from __future__ import annotations

from dataclasses import dataclass
import math

from .ctheory import d1_kangaroo_required_ops

# Source: https://raw.githubusercontent.com/RetiredC/RCKangaroo/main/README.md
# (8 GKeys/s on RTX 4090; 4 GKeys/s on RTX 3090). RCKangaroo's
# GpuKang.cpp:462,486 computes MKeys/s from kangaroo-jump count and elapsed
# milliseconds; RCKangaroo.cpp:299 converts exp_ops/1e6 using the same speed,
# so GKeys/s here means group operations (jumps) per second.
GPU_THROUGHPUT_PROFILES: dict[str, float] = {
    "RTX 4090": 8.0e9,
    "RTX 3090": 4.0e9,
}

GPU_PROFILE_SOURCE = (
    "RetiredC/RCKangaroo README, "
    "https://raw.githubusercontent.com/RetiredC/RCKangaroo/main/README.md"
)


@dataclass(frozen=True)
class VultrGpuPlan:
    plan_id: str
    gpu: str
    hourly_usd: float
    locations: tuple[str, ...]

    @property
    def available(self) -> bool:
        return bool(self.locations)


# Verified from the user's live /v2/plans?type=vcg and /v2/plans-metal
# response. Hourly values are monthly price / 730; no throughput is inferred
# for these plans.
VULTR_GPU_PLANS: tuple[VultrGpuPlan, ...] = (
    VultrGpuPlan(
        "vcg-a16-2c-8g-2vram", "A16", 0.059,
        ("ewr", "ord", "atl", "lhr", "fra", "sjc", "nrt", "sgp", "blr"),
    ),
    VultrGpuPlan(
        "vcg-a40-1c-5g-2vram", "A40", 0.075,
        ("ewr", "lax", "lhr", "fra", "nrt", "blr"),
    ),
    VultrGpuPlan("vcg-a40-4c-20g-8vram", "A40", 0.288, ("fra", "sgp")),
    VultrGpuPlan(
        "vcg-a16-6c-64g-16vram", "A16", 0.471,
        ("ewr", "ord", "atl", "lhr", "fra", "sjc", "nrt", "sgp", "blr"),
    ),
    VultrGpuPlan(
        "vcg-a16-24c-256g-64vram", "A16", 1.884,
        ("ewr", "ord", "atl", "sgp", "blr"),
    ),
    VultrGpuPlan(
        "vbm-112c-2048gb-8-a100-gpu", "8x A100 SXM 80GB", 20.62,
        ("ewr", "fra"),
    ),
    VultrGpuPlan("vbm-112c-2048gb-8-h100-gpu", "8x H100", 22.02, ()),
    VultrGpuPlan("vbm-48c-1024gb-4-a100-gpu", "4x A100", 9.59, ()),
    VultrGpuPlan("vbm-72c-480gb-gh200-gpu", "GH200", 2.75, ()),
)

PLAYBOOK_COMPLETION_FACTOR = 2.5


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
    completion_factor: float = 1.0,
    hourly_rate: float | None = None,
) -> dict[str, float | int | str | None]:
    """Estimate wall time and optional cost for parallel GPU slots.

    ``completion_factor`` is one for raw export estimates. The playbook uses
    ``PLAYBOOK_COMPLETION_FACTOR`` as a conservative multiplier. ``hourly_rate``
    must be supplied separately when a currently rentable provider plan is
    known; it defaults to ``None`` rather than inventing a price.
    """
    try:
        gops = GPU_THROUGHPUT_PROFILES[gpu_name]
    except KeyError as exc:
        raise ValueError(f"no published throughput profile for {gpu_name!r}") from exc
    slots = len(r1_values)
    if not slots:
        return {"slots": 0, "gpu": gpu_name, "wall_hours": 0.0, "cost_usd": None}

    if ops_per_slot_list and len(ops_per_slot_list) == slots:
        hr_per_slot = (
            sum(ops / max(gops, 1.0) / 3600.0 for ops in ops_per_slot_list)
            / num_gpus
        )
        ops_bits = math.log2(ops_per_slot_list[0]) if ops_per_slot_list[0] > 0 else 0.0
    else:
        hr_per_slot = sum(estimate_slot_hours(r1, gops) for r1 in r1_values) / num_gpus
        ops_bits = math.log2(ops_per_slot(r1_values[0])) if r1_values else 0.0
    hr_per_slot *= completion_factor
    cost = hr_per_slot * num_gpus * hourly_rate if hourly_rate is not None else None
    return {
        "slots": slots,
        "gpu": gpu_name,
        "gpus": num_gpus,
        "ops_bits_per_slot": round(ops_bits, 2),
        "wall_hours": round(hr_per_slot, 1),
        "wall_days": round(hr_per_slot / 24, 2),
        "cost_usd": round(cost, 0) if cost is not None else None,
        "completion_factor": completion_factor,
        "throughput_source": GPU_PROFILE_SOURCE,
        "hourly_rate": hourly_rate,
    }
