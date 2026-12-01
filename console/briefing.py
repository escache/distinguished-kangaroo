"""Live hunt briefing for the command dashboard.

Combines the C-Theory tower, hunt-plan calibration, slot-budget identity, and
catalog GPU estimates. Cached per process: the CSV is the source of truth and
does not change under a running console.
"""

from __future__ import annotations

import threading
from typing import Any

try:
    from console.math_tower import tower_for_puzzle
except ModuleNotFoundError:
    from math_tower import tower_for_puzzle

_LOCK = threading.Lock()
_CACHE: dict[int, dict[str, Any]] = {}
FOCUS_SLOTS = 96
GPU_COUNT = 8


def compute_briefing(number: int) -> dict[str, Any]:
    tower = tower_for_puzzle(number)
    payload: dict[str, Any] = {
        "puzzle": number,
        "tower": tower,
        "calibration": None,
        "budget": None,
        "gpu": [],
        "slot_model": None,
        "errors": [],
    }

    try:
        from kangaroo_solver.hunt_plan import calibration_summary

        payload["calibration"] = calibration_summary(number)
    except Exception as exc:  # noqa: BLE001 — surface import/data failures to the UI
        payload["errors"].append(f"calibration: {exc}")

    try:
        from kangaroo_solver.ctheory_arithmetic import slot_budget

        payload["budget"] = slot_budget(number).as_dict()
    except Exception as exc:  # noqa: BLE001
        payload["errors"].append(f"budget: {exc}")

    try:
        from kangaroo_solver.ctheory import fused_r2
        from kangaroo_solver.gpu_cost import GPU_PROFILES, estimate_batch

        fused = fused_r2(number)
        r2 = max(1, int(round(fused)))
        r1 = r2**3
        payload["slot_model"] = {
            "fused_r2": round(fused, 2),
            "r2": r2,
            "r1": r1,
            "r1_bits": r1.bit_length(),
            "focus_slots": FOCUS_SLOTS,
            "gpus": GPU_COUNT,
            "note": (
                f"Representative D1 slot uses R₁ ≈ FUSED(R₂)³ = {r2}³. "
                f"Wall times assume {GPU_COUNT} GPUs at catalog RCKangaroo "
                "throughput. A slot only helps if (R₁, C₁) is correct; the "
                "headline C-Theory speedup is retracted."
            ),
        }
        fleet = []
        for name, _rate, _gops, _cap in GPU_PROFILES:
            one = estimate_batch([r1], num_gpus=GPU_COUNT, gpu_name=name, include_cost=True)
            fan = estimate_batch(
                [r1] * FOCUS_SLOTS, num_gpus=GPU_COUNT, gpu_name=name, include_cost=True
            )
            fleet.append({"gpu": name, "one_slot": one, "focus_96": fan})
        payload["gpu"] = fleet
    except Exception as exc:  # noqa: BLE001
        payload["errors"].append(f"gpu: {exc}")

    return payload


def briefing(number: int, *, refresh: bool = False) -> dict[str, Any]:
    if number < 1 or number > 160:
        raise ValueError("puzzle must be 1–160")
    with _LOCK:
        if not refresh and number in _CACHE:
            return _CACHE[number]
    data = compute_briefing(number)
    with _LOCK:
        _CACHE[number] = data
    return data
