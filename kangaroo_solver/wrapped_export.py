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
    NARROW_PRESETS,
    NARROW_STRATEGIES,
    SearchNarrowing,
    build_research_jobs,
    c1_search_order,
    c2_search_order,
    fused_ranked_r2_jobs,
    narrowed_r2_jobs,
    phase2_stride,
    strategic_delta2_hints,
    trailing_decomp,
    trailing_prime_hypothesis,
)

Delta2Mode = Literal["auto", "strategic", "full", "single"]
ExportTier = Literal["minimal", "narrow", "focus", "lattice", "quick", "normal", "wide"]


def tier_r2_pct(tier: ExportTier) -> float:
    return {
        "minimal": 0.0,
        "narrow": 0.0,
        "focus": 0.0,
        "lattice": 0.0,
        "quick": 0.01,
        "normal": 0.03,
        "wide": 0.05,
    }[tier]


def _slot_from_r2_job(
    n: int,
    *,
    prio: int,
    r2: int,
    c2: int,
    delta2: int,
    c1: int,
    label: str,
    window: int,
    lo: int,
    hi: int,
    pub: str,
    target: Any,
    delta2_mode: str,
) -> dict[str, Any]:
    base = r2**3 + c2 * r2**2
    r1 = base + delta2
    span, max_steps = phase3_cpu_budget(r1, window)
    p3_mode = phase3_mode(r1, n, window)
    if p3_mode == "d1":
        _, _, max_steps = d1_kangaroo_budget(r1)
        wrapped_bits = math.log2(kangaroo_ops(math.log2(r1 * r1)))
    else:
        wrapped_bits = math.log2(kangaroo_ops(math.log2(max(span, 2))))
    d1_lo, d1_hi = puzzle_bounded_d1(r1, c1, lo, hi)
    d1_bits = (d1_hi - d1_lo + 1).bit_length() if d1_hi >= d1_lo else 0
    return {
        "priority": prio,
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
        "phase2_stride": 1,
        "delta2_mode": delta2_mode,
        "r2_label": label,
        "algorithm": "wrapped_ct" if p3_mode == "wrapped" else "d1_kangaroo",
        "wrapped_ops_bits": round(wrapped_bits, 2),
        "span_bits": round(math.log2(max(span, 2)), 2),
        "d1_raw_bits": d1_bits,
        "speedup_vs_d1": round(d1_bits - wrapped_bits, 1) if d1_bits else 0.0,
        "seed": (r2 << 20) ^ (c2 << 10) ^ delta2 ^ (c1 << 6),
    }


def build_fused_ranked_slots(
    n: int,
    *,
    max_slots: int | None = None,
    max_r2: int | None = None,
    window: int = 7,
    max_delta2_per_job: int | None = None,
    narrowing: SearchNarrowing | str | None = None,
    c2_values: tuple[int, ...] | None = None,
    c1_values: tuple[int, ...] | None = None,
) -> list[dict[str, Any]]:
    """
    Slots ordered by FUSED distance over feasible R2 lattice (Tier I).

    narrowing: optional filters to shrink R2 set before ranking.
    c2_values / c1_values: further shrink Phase-2/3 expansion per R2.
    """
    target = get_puzzle(n)
    if not target or not target.public_key:
        raise SystemExit(f"puzzle #{n} missing pubkey")
    lo, hi = target.range_min, target.range_max
    pub = target.public_key
    c1_order = c1_values or c1_search_order(n)
    c2_order = c2_values or c2_search_order(n)
    cap = max_delta2_per_job or DEFAULT_DELTA2_HINTS_MAX

    if narrowing is not None:
        r2_jobs = narrowed_r2_jobs(n, narrowing, max_r2=max_r2)
    else:
        r2_jobs = fused_ranked_r2_jobs(n, max_r2=max_r2)

    raw: list[tuple[int, dict[str, Any]]] = []
    seen: set[tuple[int, int, int, int]] = set()

    for rank_prio, r2, label in r2_jobs:
        for c2_i, c2 in enumerate(c2_order):
            hints = strategic_delta2_hints(r2, c2, lo, hi, n)
            for hint_i, (delta2, r1) in enumerate(
                enumerate_feasible_delta2(
                    r2, c2, lo, hi, stride=1, max_results=cap,
                    hints=hints, hints_only=True,
                )
            ):
                for c1_i, c1 in enumerate(c1_order):
                    key = (r2, c2, delta2, c1)
                    if key in seen:
                        continue
                    d1_lo, d1_hi = puzzle_bounded_d1(r1, c1, lo, hi)
                    if d1_lo > d1_hi:
                        continue
                    seen.add(key)
                    slot_prio = rank_prio * 10_000 + c2_i * 1_000 + hint_i * 10 + c1_i
                    raw.append((
                        slot_prio,
                        _slot_from_r2_job(
                            n, prio=slot_prio, r2=r2, c2=c2, delta2=delta2, c1=c1,
                            label=label, window=window, lo=lo, hi=hi, pub=pub,
                            target=target, delta2_mode="strategic",
                        ),
                    ))

    raw.sort(key=lambda x: x[0])
    slots = [s for _, s in raw]
    if max_slots is not None:
        slots = slots[:max_slots]
    for i, s in enumerate(slots):
        s["id"] = i
    return slots


def build_narrow_slots(
    n: int,
    *,
    preset: str = "two_phase",
    max_slots: int | None = 96,
    window: int = 7,
    tight_c1: bool = True,
) -> list[dict[str, Any]]:
    """
    Tier I narrowed search with LOO-validated presets.

    Default two_phase: 2429 → 1195 R2 (51% reduction), covers FUSED + TRAILING bands.
    tight_c1=True: C1=2 only (#130 neighbor) so 96 slots = 96 distinct R2.
    """
    if preset not in NARROW_PRESETS and preset not in NARROW_STRATEGIES:
        raise ValueError(
            f"unknown narrow preset {preset!r}; choose from "
            f"{list(NARROW_PRESETS) + list(NARROW_STRATEGIES)}"
        )
    c1_vals = (2,) if tight_c1 and n >= 130 else c1_search_order(n)
    return build_fused_ranked_slots(
        n,
        max_slots=max_slots,
        window=window,
        narrowing=preset,
        max_delta2_per_job=1,
        c2_values=(0,),
        c1_values=c1_vals,
    )


def build_minimal_slots(n: int, *, window: int = 7, fused_first: bool = True) -> list[dict[str, Any]]:
    """
    One slot: default is top FUSED-ranked feasible R2 (Tier I).

    Set fused_first=False for legacy TRAILING-prime slot (Tier II bet).
    """
    if fused_first:
        slots = build_fused_ranked_slots(
            n,
            max_slots=1,
            window=window,
            narrowing="fused_1pct",
            max_delta2_per_job=1,
            c2_values=(0,),
            c1_values=(2,) if n >= 130 else c1_search_order(n),
        )
        if slots:
            return slots
    return _build_trailing_minimal_slot(n, window=window)


def _build_trailing_minimal_slot(n: int, *, window: int = 7) -> list[dict[str, Any]]:
    """Legacy: one TRAILING (R2,C2,Δ2,C1) slot — Tier II metadata bet."""
    target = get_puzzle(n)
    if not target or not target.public_key:
        raise SystemExit(f"puzzle #{n} missing pubkey")
    lo, hi = target.range_min, target.range_max
    tr2, tc2, td2, c1 = trailing_prime_hypothesis()
    base = tr2**3 + tc2 * tr2**2
    r1 = base + td2
    span, max_steps = phase3_cpu_budget(r1, window)
    p3_mode = phase3_mode(r1, n, window)
    if p3_mode == "d1":
        _, _, max_steps = d1_kangaroo_budget(r1)
    return [{
        "id": 0,
        "priority": 0,
        "puzzle": n,
        "pubkey": target.public_key,
        "address": target.address,
        "range_min": lo,
        "range_max": hi,
        "r2": tr2,
        "c2": tc2,
        "delta2": td2,
        "r1": r1,
        "c1": c1,
        "window": window,
        "span": span,
        "max_steps": max_steps,
        "phase3_mode": p3_mode,
        "phase2_stride": 1,
        "delta2_mode": "minimal",
        "r2_label": "trailing_prime",
        "algorithm": "d1_kangaroo" if p3_mode == "d1" else "wrapped_ct",
        "wrapped_ops_bits": round(math.log2(kangaroo_ops(math.log2(r1 * r1))), 2),
        "span_bits": round(math.log2(max(span, 2)), 2),
        "d1_raw_bits": (r1 * r1).bit_length(),
        "speedup_vs_d1": 0.0,
        "seed": (tr2 << 20) ^ (tc2 << 10) ^ td2 ^ (c1 << 6),
    }]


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
