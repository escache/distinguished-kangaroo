"""Build C-Theory hunt slots: Phase 2 (Δ2) → Phase 3 (D1 kangaroo / Wrapped CT)."""

from __future__ import annotations

import math
from typing import Any

from .ctheory import (
    fused_r2,
    kangaroo_ops,
    phase3_cpu_budget,
    phase3_mode,
    puzzle_bounded_d1,
    wrapped_ct_window,
    d1_kangaroo_budget,
)
from .phase2 import enumerate_feasible_delta2, phase2_stride_for_tier
from .puzzle_db import get_puzzle
from .research import (
    build_research_jobs,
    c1_search_order,
    phase2_stride,
    trailing_decomp,
)


def _delta2_hints(r2: int, c2: int, n: int) -> tuple[int, ...]:
    hints: list[int] = []
    if n == 135:
        tr2, tc2, td2 = trailing_decomp()
        if r2 == tr2 and c2 == tc2:
            hints.append(td2)
    return tuple(hints)


def build_wrapped_slots(
    n: int,
    r2_pct: float,
    *,
    include_trailing: bool = True,
    trailing_only: bool = False,
    window: int = 7,
    max_slots: int | None = None,
    single_delta2: bool = False,
    phase2_full: bool = True,
    max_delta2_per_job: int | None = None,
) -> list[dict[str, Any]]:
    """
    One slot = one Phase-3 job at validated (R2, C2, Δ2, R1, C1).

    Phase 2 scans Δ2 ∈ [0, R2²) (feasibility interval) before Phase 3.
    """
    target = get_puzzle(n)
    if not target or not target.public_key:
        raise SystemExit(f"puzzle #{n} missing pubkey")

    lo, hi = target.range_min, target.range_max
    pub = target.public_key
    c1_order = c1_search_order(n)

    jobs = build_research_jobs(
        n, r2_pct,
        include_trailing=include_trailing,
        trailing_only=trailing_only,
    )

    seen: set[tuple[int, int, int, int]] = set()
    raw: list[tuple[int, dict[str, Any]]] = []

    for prio, r2, c2, label in jobs:
        stride = 1 if phase2_full and (r2_pct <= 0 or single_delta2) else phase2_stride(n, r2, r2_pct)
        if not phase2_full:
            stride = max(stride, phase2_stride_for_tier(r2, r2_pct))

        hints = _delta2_hints(r2, c2, n)
        delta_iter = enumerate_feasible_delta2(
            r2, c2, lo, hi,
            stride=stride,
            max_results=1 if single_delta2 else max_delta2_per_job,
            hints=hints,
        )

        for delta2, r1 in delta_iter:
            span, max_steps = phase3_cpu_budget(r1, window)
            mode = phase3_mode(r1, n, window)
            if mode == "d1":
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
                slot_prio = prio + i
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
                            "phase3_mode": mode,
                            "phase2_stride": stride,
                            "r2_label": label,
                            "algorithm": "wrapped_ct" if mode == "wrapped" else "d1_kangaroo",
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
    return {
        "puzzle": n,
        "algorithm": algo,
        "count": len(slots),
        "fused_r2": fused_r2(n),
        "trailing": {"r2": tr2, "c2": tc2, "delta2": td2},
        "note": (
            "Phase 2 Δ2 scan → Phase 3 per validated R1. "
            "N≥130 uses GPU D1 kangaroo (~2^46 ops/slot)."
        ),
        "slots": slots,
    }
