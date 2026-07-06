"""Build C-Theory hunt slots: Phase 2 (Δ2) → Phase 3 (D1 kangaroo / Wrapped CT)."""

from __future__ import annotations

import math
from typing import Any, Literal

from .ctheory import (
    fused_r2,
    kangaroo_ops,
    phase3_cpu_budget,
    phase3_mode,
    puzzle_bounded_d1,
    d1_kangaroo_budget,
)
from .phase2 import enumerate_feasible_delta2, phase2_stride_for_tier
from .puzzle_db import get_puzzle
from .research import (
    DEFAULT_DELTA2_HINTS_MAX,
    build_research_jobs,
    c1_search_order,
    phase2_stride,
    strategic_delta2_hints,
    trailing_decomp,
)

Delta2Mode = Literal["auto", "strategic", "full", "single"]


def _resolve_delta2_mode(
    r2_pct: float,
    *,
    delta2_mode: Delta2Mode,
    single_delta2: bool,
) -> Delta2Mode:
    if single_delta2:
        return "single"
    if delta2_mode != "auto":
        return delta2_mode
    # Focus / anchor tiers: strategic hints only (not full R2² scan).
    if r2_pct <= 0:
        return "strategic"
    return "full"


def build_wrapped_slots(
    n: int,
    r2_pct: float,
    *,
    include_trailing: bool = True,
    trailing_only: bool = False,
    window: int = 7,
    max_slots: int | None = None,
    single_delta2: bool = False,
    delta2_mode: Delta2Mode = "auto",
    phase2_full: bool = True,
    max_delta2_per_job: int | None = None,
) -> list[dict[str, Any]]:
    """
    One slot = one Phase-3 job at validated (R2, C2, Δ2, R1, C1).

    delta2_mode:
      strategic — TRAILING + estimate + band hints only (focus/GPU default)
      full      — stride scan over feasible Δ2 interval
      single    — legacy: first feasible Δ2 only (deprecated)
    """
    target = get_puzzle(n)
    if not target or not target.public_key:
        raise SystemExit(f"puzzle #{n} missing pubkey")

    lo, hi = target.range_min, target.range_max
    pub = target.public_key
    c1_order = c1_search_order(n)
    mode = _resolve_delta2_mode(r2_pct, delta2_mode=delta2_mode, single_delta2=single_delta2)

    jobs = build_research_jobs(
        n, r2_pct,
        include_trailing=include_trailing,
        trailing_only=trailing_only,
    )

    seen: set[tuple[int, int, int, int]] = set()
    raw: list[tuple[int, dict[str, Any]]] = []

    for prio, r2, c2, label in jobs:
        hints = strategic_delta2_hints(r2, c2, lo, hi, n)
        if mode == "strategic":
            cap = max_delta2_per_job or DEFAULT_DELTA2_HINTS_MAX
            stride = 1
            hints_only = True
            max_results = cap
        elif mode == "single":
            stride = 1
            hints_only = False
            max_results = 1
        else:
            stride = 1 if phase2_full else phase2_stride(n, r2, r2_pct)
            if not phase2_full:
                stride = max(stride, phase2_stride_for_tier(r2, r2_pct))
            hints_only = False
            max_results = max_delta2_per_job

        delta_iter = enumerate_feasible_delta2(
            r2, c2, lo, hi,
            stride=stride,
            max_results=max_results,
            hints=hints,
            hints_only=hints_only,
        )

        for hint_i, (delta2, r1) in enumerate(delta_iter):
            span, max_steps = phase3_cpu_budget(r1, window)
            p3_mode = phase3_mode(r1, n, window)
            if p3_mode == "d1":
                _, _, d1_steps = d1_kangaroo_budget(r1)
                max_steps = d1_steps
                wrapped_bits = math.log2(kangaroo_ops(math.log2(r1 * r1)))
            else:
                wrapped_bits = math.log2(kangaroo_ops(math.log2(max(span, 2))))

            for i, c1 in enumerate(c1_order):
                key = (r2, c2, delta2, c1)
                if key in seen:
                    continue
                d1_lo, d1_hi = puzzle_bounded_d1(r1, c1, lo, hi)
                if d1_lo > d1_hi:
                    continue
                seen.add(key)
                d1_bits = (d1_hi - d1_lo + 1).bit_length()
                slot_prio = prio + hint_i * len(c1_order) + i
                raw.append(
                    (
                        slot_prio,
                        {
                            "priority": slot_prio,
                            "puzzle": n,
                            "pubkey": pub,
                            "address": target.address,
                            "range_min": lo,
                            "range_max": hi,
                            "r2": r2,
                            "c2": c2,
                            "delta2": delta2,
                            "r1": r1,
                            "c1": c1,
                            "window": window,
                            "span": span,
                            "max_steps": max_steps,
                            "phase3_mode": p3_mode,
                            "phase2_stride": stride,
                            "delta2_mode": mode,
                            "r2_label": label,
                            "algorithm": "wrapped_ct" if p3_mode == "wrapped" else "d1_kangaroo",
                            "wrapped_ops_bits": round(wrapped_bits, 2),
                            "span_bits": round(math.log2(max(span, 2)), 2),
                            "d1_raw_bits": d1_bits,
                            "speedup_vs_d1": round(d1_bits - wrapped_bits, 1),
                            "seed": (r2 << 20) ^ (c2 << 10) ^ delta2 ^ (c1 << 6),
                        },
                    )
                )

    raw.sort(key=lambda x: (x[0], x[1]["r2"], x[1]["c1"]))
    slots = [s for _, s in raw]
    if max_slots is not None:
        slots = slots[:max_slots]
    for i, s in enumerate(slots):
        s["id"] = i
    return slots


def manifest_summary(n: int, slots: list[dict[str, Any]]) -> dict[str, Any]:
    tr2, tc2, td2 = trailing_decomp()
    modes = {s.get("phase3_mode") for s in slots}
    algo = "d1_kangaroo" if modes == {"d1"} else "mixed"
    delta2_modes = {s.get("delta2_mode") for s in slots}
    return {
        "puzzle": n,
        "algorithm": algo,
        "count": len(slots),
        "fused_r2": fused_r2(n),
        "delta2_mode": sorted(delta2_modes),
        "trailing": {"r2": tr2, "c2": tc2, "delta2": td2},
        "note": (
            "Phase 2 strategic Δ2 hints → Phase 3 per validated R1. "
            "N≥130 uses GPU D1 kangaroo (~2^46 ops/slot)."
        ),
        "slots": slots,
    }
