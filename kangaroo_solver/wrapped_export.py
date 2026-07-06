"""Build Wrapped CT hunt slots for puzzle #135 (correct ~2^25 phase-3 path)."""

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
from .puzzle_db import get_puzzle
from .research import (
    build_research_jobs,
    c1_search_order,
    delta2_candidates,
    trailing_decomp,
)


def r1_feasible(r1: int, lo: int, hi: int) -> bool:
    r1c = r1**3
    return not (r1c + 2 * r1 * r1 + (r1 * r1 - 1) < lo or r1c > hi)


def build_wrapped_slots(
    n: int,
    r2_pct: float,
    *,
    include_trailing: bool = True,
    trailing_only: bool = False,
    window: int = 7,
    max_slots: int | None = None,
    single_delta2: bool = False,
) -> list[dict[str, Any]]:
    """
    One slot = one Wrapped CT kangaroo (r2, c2, delta2, c1).
    Each slot costs ~2^25 EC ops, not ~2^45 for raw D1 export.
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

    for prio, r2, c2, hint, deep in jobs:
        deltas = delta2_candidates(r2, c2, lo, hi, hint=hint, deep=deep)
        if single_delta2:
            deltas = deltas[:1]
        for delta2 in deltas:
            r1 = r2**3 + c2 * r2**2 + delta2
            if not r1_feasible(r1, lo, hi):
                continue
            span, max_steps = phase3_cpu_budget(r1, window)
            mode = phase3_mode(r1, n, window)
            if mode == "d1":
                d1_lo, d1_hi, d1_steps = d1_kangaroo_budget(r1)
                max_steps = d1_steps
                wrapped_bits = math.log2(kangaroo_ops(math.log2(r1 * r1)))
            else:
                d1_lo, d1_hi = 0, r1 * r1 - 1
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
    return {
        "puzzle": n,
        "algorithm": "wrapped_ct",
        "count": len(slots),
        "fused_r2": fused_r2(n),
        "trailing": {"r2": tr2, "c2": tc2, "delta2": td2},
        "note": (
            "Wrapped CT multi-target kangaroo (~2^25 ops/slot). "
            "Do NOT use legacy export_ctheory_phase3.py D1 configs (~2^45)."
        ),
        "slots": slots,
    }
