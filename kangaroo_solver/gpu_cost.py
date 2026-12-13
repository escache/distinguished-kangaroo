"""GPU throughput and cost estimates for C-Theory D1 kangaroo slots.

Throughput (verify with `bash vultr/benchmark_gpu.sh` on the actual box):
  - 4090/5090 figures are RCKangaroo v4 turbo kernels, which exist only for
    compute capability 8.9 and 12.0. Everything else runs the generic CUDA
    kernel, where upstream recommends RCKangaroo 3.x instead.
  - A100/H100 rates are unmeasured order-of-magnitude estimates for that
    generic path; a benchmark report overrides them via `measured_gops()`.

Pricing (verify before budgeting — cloud catalogs change):
  - 4090/5090 are RunPod/Lambda rates; Vultr does not sell either card.
  - A100 SXM is Vultr's 8-GPU bare metal preemptible rate ($11.92/hr / 8).
  - Playbook applies a 2.5x completion factor via `PLAYBOOK_COMPLETION_FACTOR`.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path

from .ctheory import d1_kangaroo_required_ops
from .gpu_bench import TURBO_CAPS, load_measured_gops

BENCHMARK_REPORT = Path("output/gpu_benchmark.json")

# name, $/hr, sustained secp256k1 ops/s, compute capability
GPU_PROFILES: tuple[tuple[str, float, float, int], ...] = (
    ("RTX 4090", 0.69, 14.5e9, 89),
    ("RTX 5090", 0.99, 19.3e9, 120),
    ("RTX 3090", 0.50, 4.0e9, 86),
    ("A100 SXM", 1.49, 5.0e9, 80),
    ("H100 SXM", 3.29, 8.0e9, 90),
)

GPU_THROUGHPUT_PROFILES: dict[str, float] = {
    name: gops for name, _rate, gops, _cap in GPU_PROFILES
}

GPU_PROFILE_SOURCE = (
    "RCKangaroo v4 turbo README + vultr/benchmark_gpu.sh measured override"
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


def has_turbo_kernel(gpu_name: str) -> bool:
    """Whether RCKangaroo v4 ships an asm kernel for this card."""
    return any(name == gpu_name and cap in TURBO_CAPS for name, _, _, cap in GPU_PROFILES)


def measured_gops(path: Path = BENCHMARK_REPORT) -> float | None:
    """Aggregate ops/s from `vultr/benchmark_gpu.sh`, if it has been run."""
    gops = load_measured_gops(path)
    return gops * 1e9 if gops else None


def _profile_gops(gpu_name: str) -> float:
    profile = next((p for p in GPU_PROFILES if p[0] == gpu_name), None)
    if profile is None:
        raise ValueError(f"no published throughput profile for {gpu_name!r}")
    measured = measured_gops()
    if measured is not None:
        return measured
    return profile[2]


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
    completion_factor: float = 1.0,
    hourly_rate: float | None = None,
    include_cost: bool = False,
) -> dict[str, float | int | str | None]:
    """Estimate wall time and optional cost for parallel GPU slots.

    ``completion_factor`` is one for raw export estimates. The playbook uses
    ``PLAYBOOK_COMPLETION_FACTOR`` as a conservative multiplier. Set
    ``include_cost=True`` to apply catalog ``$/hr`` from ``GPU_PROFILES``, or
    pass ``hourly_rate`` explicitly.
    """
    profile = next((p for p in GPU_PROFILES if p[0] == gpu_name), None)
    if profile is None:
        raise ValueError(f"no published throughput profile for {gpu_name!r}")
    name, default_rate, _catalog_gops, _cap = profile
    gops = _profile_gops(gpu_name)

    slots = len(r1_values)
    if not slots:
        return {"slots": 0, "gpu": name, "wall_hours": 0.0, "cost_usd": None}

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
    rate: float | None = None
    cost: float | None = None
    if include_cost:
        rate = hourly_rate if hourly_rate is not None else default_rate
        if rate:
            cost = hr_per_slot * num_gpus * rate
    elif hourly_rate is not None:
        rate = hourly_rate
        cost = hr_per_slot * num_gpus * rate

    return {
        "slots": slots,
        "gpu": name,
        "gpus": num_gpus,
        "ops_bits_per_slot": round(ops_bits, 2),
        "wall_hours": round(hr_per_slot, 1),
        "wall_days": round(hr_per_slot / 24, 2),
        "cost_usd": round(cost, 0) if cost is not None else None,
        "completion_factor": completion_factor,
        "throughput_source": GPU_PROFILE_SOURCE,
        "hourly_rate": rate,
        "throughput_gops": round(gops / 1e9, 2),
    }
