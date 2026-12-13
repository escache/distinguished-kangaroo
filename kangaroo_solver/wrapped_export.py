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
    c2_focus_order,
    c2_search_order,
    fused_ranked_r2_jobs,
    narrowed_r2_jobs,
    phase2_stride,
    strategic_delta2_hints,
    trailing_decomp,
    trailing_prime_hypothesis,
)

Delta2Mode = Literal["auto", "strategic", "full", "single"]
ExportTier = Literal[
    "minimal", "anchor", "narrow", "focus", "lattice", "quick", "normal", "wide",
]

PRIMARY_R2_LABELS = frozenset({
    "gap5_predict", "fused", "linreg", "trailing", "trailing_prime",
})


def _is_primary_r2(label: str, prio: int) -> bool:
    return label in PRIMARY_R2_LABELS


def tier_r2_pct(tier: ExportTier, n: int = 135) -> float:
    from .hunt_plan import default_r2_pct

    return default_r2_pct(n, tier)


def cap_slots_diverse(slots: list[dict[str, Any]], max_slots: int) -> list[dict[str, Any]]:
    """
    When capping GPU slots, prefer globally highest-priority slots first, then
    ensure distinct R2 coverage so one γ3 band edge cannot monopolize the budget.
    """
    if len(slots) <= max_slots:
        return slots

    ordered = sorted(slots, key=lambda s: (s["priority"], s["r2"], s["c1"]))
    primary_labels = {
        "gap5_predict", "fused", "pn_weighted", "linreg", "trailing", "trailing_prime",
    }

    primary: list[dict[str, Any]] = []
    rest: list[dict[str, Any]] = []
    for slot in ordered:
        if slot.get("r2_label") in primary_labels or slot["priority"] < 30:
            primary.append(slot)
        else:
            rest.append(slot)

    out: list[dict[str, Any]] = []
    seen: set[tuple[int, int, int, int]] = set()

    def add(slot: dict[str, Any]) -> None:
        key = (slot["r2"], slot["c2"], slot["delta2"], slot["c1"])
        if key not in seen and len(out) < max_slots:
            seen.add(key)
            out.append(slot)

    for slot in primary:
        add(slot)
        if len(out) >= max_slots:
            break

    by_r2: dict[int, list[dict[str, Any]]] = {}
    for slot in rest:
        by_r2.setdefault(slot["r2"], []).append(slot)
    r2_order = sorted(by_r2.keys(), key=lambda r2: by_r2[r2][0]["priority"])

    while len(out) < max_slots:
        progress = False
        for r2 in r2_order:
            group = by_r2[r2]
            while group and len(out) < max_slots:
                slot = group.pop(0)
                key = (slot["r2"], slot["c2"], slot["delta2"], slot["c1"])
                if key in seen:
                    continue
                add(slot)
                progress = True
                break
            if len(out) >= max_slots:
                break
        if not progress:
            break

    out.sort(key=lambda s: (s["priority"], s["r2"], s["c1"]))
    for i, slot in enumerate(out):
        slot["id"] = i
    return out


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


def build_csp_slots(
    n: int,
    *,
    narrowing: str = "two_phase",
    max_slots: int = 96,
    max_delta2: int = DEFAULT_DELTA2_HINTS_MAX,
    window: int = 7,
    extra_constraints: dict | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Build hunt slots via the CSP solver (injectable constraints, prune metrics).

    Returns (slots, stats_dict) for audit / backtest comparison with phase scripts.
    """
    from .csp import CSPConfig, CSPSolver

    target = get_puzzle(n)
    if not target or not target.public_key:
        raise SystemExit(f"puzzle #{n} missing pubkey")
    lo, hi = target.range_min, target.range_max
    pub = target.public_key

    solver = CSPSolver(
        CSPConfig(
            puzzle=n,
            narrowing=narrowing,
            max_slots=max_slots,
            max_delta2=max_delta2,
        )
    )
    if extra_constraints:
        for name, fn in extra_constraints.items():
            solver.add_constraint(name, fn)

    assignments, stats = solver.enumerate_slots(max_slots=max_slots)
    slots: list[dict[str, Any]] = []
    for i, a in enumerate(assignments):
        r1 = a.r2**3 + a.c2 * a.r2**2 + a.delta2
        slots.append(
            _slot_from_r2_job(
                n,
                prio=i,
                r2=a.r2,
                c2=a.c2,
                delta2=a.delta2,
                c1=a.c1,
                label=f"csp_g{a.gamma3}",
                window=window,
                lo=lo,
                hi=hi,
                pub=pub,
                target=target,
                delta2_mode="csp",
            )
        )
    for j, slot in enumerate(slots):
        slot["id"] = j
    return slots, stats.as_dict()


def build_minimal_slots(
    n: int,
    *,
    window: int = 7,
    fused_first: bool = True,
    include_trailing: bool | None = None,
) -> list[dict[str, Any]]:
    """
    One slot: default is top FUSED-ranked feasible R2 (Tier I).

    Set fused_first=False for legacy TRAILING-prime slot (Tier II bet).
    Passing include_trailing explicitly preserves the focus-export API:
    True selects TRAILING prime; False selects the gap-5 model prime.
    """
    if include_trailing is not None:
        return _build_trailing_minimal_slot(
            n, window=window, include_trailing=include_trailing,
        )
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
    return _build_trailing_minimal_slot(n, window=window, include_trailing=True)


def build_anchor_slots(
    n: int,
    *,
    window: int = 7,
    max_anchors: int = 3,
) -> list[dict[str, Any]]:
    """
    Post-#135 hunt: up to three distinct R₂ model anchors (gap5, FUSED, gap15/linreg).

    Each anchor gets one strategic Δ₂ hint and C₁=2 when N≥130.
    """
    from .hunt_plan import anchor_r2_targets

    target = get_puzzle(n)
    if not target or not target.public_key:
        raise SystemExit(f"puzzle #{n} missing pubkey")
    lo, hi = target.range_min, target.range_max
    pub = target.public_key
    c1_order = (2,) if n >= 130 else c1_search_order(n)
    c2 = 0

    slots: list[dict[str, Any]] = []
    for prio, anchor in enumerate(anchor_r2_targets(n)[:max_anchors]):
        r2 = anchor.r2
        hints = strategic_delta2_hints(r2, c2, lo, hi, n)
        delta2 = hints[0] if hints else 0
        c1 = c1_order[0]
        slots.append(
            _slot_from_r2_job(
                n,
                prio=prio,
                r2=r2,
                c2=c2,
                delta2=delta2,
                c1=c1,
                label=anchor.label,
                window=window,
                lo=lo,
                hi=hi,
                pub=pub,
                target=target,
                delta2_mode="strategic",
            )
        )
    for i, s in enumerate(slots):
        s["id"] = i
        s["delta2_mode"] = "anchor"
    return slots


def _build_trailing_minimal_slot(
    n: int,
    *,
    window: int = 7,
    include_trailing: bool = True,
) -> list[dict[str, Any]]:
    """Legacy: one TRAILING (R2,C2,Δ2,C1) slot — Tier II metadata bet."""
    target = get_puzzle(n)
    if not target or not target.public_key:
        raise SystemExit(f"puzzle #{n} missing pubkey")
    lo, hi = target.range_min, target.range_max
    pub = target.public_key

    if include_trailing:
        tr2, tc2, td2, c1 = trailing_prime_hypothesis()
        label = "trailing_prime"
    else:
        from .research import sequence_r2_gap5_predict

        tr2 = sequence_r2_gap5_predict(n) or int(fused_r2(n))
        tc2 = c2_search_order(n)[0]
        hints = strategic_delta2_hints(tr2, tc2, lo, hi, n)
        td2 = hints[0] if hints else 0
        c1 = c1_search_order(n)[0]
        label = "gap5_prime"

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
        "pubkey": pub,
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
        "r2_label": label,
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


def build_focus_slots(
    n: int,
    *,
    max_slots: int = 128,
    max_delta2_per_job: int | None = None,
    window: int = 7,
    include_trailing: bool = True,
    exclude_n: int | None = None,
) -> list[dict[str, Any]]:
    """
    Focus-tier GPU export with explicit budget:
      optional 1× minimal (TRAILING or gap-5 prime)
      primary model R2 values: strategic Δ2 × all C2 × first C1
      remainder: nearest fused-window (R2,C2) one slot each
    """
    target = get_puzzle(n)
    if not target or not target.public_key:
        raise SystemExit(f"puzzle #{n} missing pubkey")

    lo, hi = target.range_min, target.range_max
    pub = target.public_key
    cap = max_delta2_per_job or DEFAULT_DELTA2_HINTS_MAX
    c1_order = c1_search_order(n)
    c2_order = c2_search_order(n)
    c2_focus = c2_focus_order(n)
    slots: list[dict[str, Any]] = []
    seen: set[tuple[int, int, int, int]] = set()

    def append_slot(prio: int, r2: int, c2: int, delta2: int, r1: int, c1: int, label: str) -> bool:
        key = (r2, c2, delta2, c1)
        if key in seen or len(slots) >= max_slots:
            return False
        d1_lo, d1_hi = puzzle_bounded_d1(r1, c1, lo, hi)
        if d1_lo > d1_hi:
            return False
        seen.add(key)
        span, max_steps = phase3_cpu_budget(r1, window)
        p3_mode = phase3_mode(r1, n, window)
        if p3_mode == "d1":
            _, _, max_steps = d1_kangaroo_budget(r1)
        wrapped_bits = math.log2(kangaroo_ops(math.log2(r1 * r1)))
        slots.append({
            "id": len(slots),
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
            "delta2_mode": "strategic",
            "r2_label": label,
            "algorithm": "d1_kangaroo" if p3_mode == "d1" else "wrapped_ct",
            "wrapped_ops_bits": round(wrapped_bits, 2),
            "span_bits": round(math.log2(max(span, 2)), 2),
            "d1_raw_bits": (d1_hi - d1_lo + 1).bit_length(),
            "speedup_vs_d1": 0.0,
            "seed": (r2 << 20) ^ (c2 << 10) ^ delta2 ^ (c1 << 6),
        })
        return True

    for slot in build_minimal_slots(n, window=window, include_trailing=include_trailing):
        append_slot(0, slot["r2"], slot["c2"], slot["delta2"], slot["r1"], slot["c1"], slot["r2_label"])

    anchor_r2s: list[tuple[int, int, str]] = []
    seen_r2: set[int] = set()
    for prio, r2, _c2, label in build_research_jobs(
        n, tier_r2_pct("focus", n), include_trailing=include_trailing,
    ):
        if label in PRIMARY_R2_LABELS and r2 not in seen_r2:
            seen_r2.add(r2)
            anchor_r2s.append((prio, r2, label))

    anchor_budget = min(32, max(12, max_slots // 8))
    per_r2_cap = max(4, min(cap, anchor_budget // max(len(anchor_r2s), 1)))
    hints_per_r2 = min(cap, per_r2_cap) if n >= 130 else 1
    for prio, r2, label in anchor_r2s:
        if len(slots) >= max_slots:
            break
        hints_added = 0
        for c2 in c2_focus:
            if len(slots) >= max_slots or hints_added >= per_r2_cap:
                break
            hints = strategic_delta2_hints(r2, c2, lo, hi, n, exclude_n=exclude_n)
            for delta2, r1 in enumerate_feasible_delta2(
                r2, c2, lo, hi, hints=hints, hints_only=True, max_results=hints_per_r2,
            ):
                if len(slots) >= max_slots or hints_added >= per_r2_cap:
                    break
                c1_candidates = (c1_order[0],) if n >= 130 else c1_order
                for c1 in c1_candidates:
                    if append_slot(prio, r2, c2, delta2, r1, c1, label):
                        hints_added += 1
                    if n >= 130:
                        break
                    if hints_added >= per_r2_cap:
                        break

    allowed_window = {"fused_window"} if not include_trailing else {"fused_window", "trailing_band"}
    exclude_r2: set[int] = set()
    if not include_trailing and n == 135:
        tr2, _, _ = trailing_decomp()
        exclude_r2.add(tr2)
    window_jobs = [
        (prio, r2, c2, label)
        for prio, r2, c2, label in build_research_jobs(
            n, tier_r2_pct("focus", n), include_trailing=include_trailing,
        )
        if (
            label not in PRIMARY_R2_LABELS
            and label in allowed_window
            and c2 in c2_focus
            and r2 not in exclude_r2
        )
    ]
    window_jobs.sort(
        key=lambda x: (x[0], x[1], c2_order.index(x[2]) if x[2] in c2_order else 9),
    )

    for prio, r2, c2, label in window_jobs:
        if len(slots) >= max_slots:
            break
        hints = strategic_delta2_hints(r2, c2, lo, hi, n, exclude_n=exclude_n)
        for delta2, r1 in enumerate_feasible_delta2(
            r2, c2, lo, hi, hints=hints, hints_only=True, max_results=1,
        ):
            append_slot(prio, r2, c2, delta2, r1, c1_order[0], label)
            break

    for i, slot in enumerate(slots):
        slot["id"] = i
    return slots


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
    exclude_n: int | None = None,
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
        hints = strategic_delta2_hints(r2, c2, lo, hi, n, exclude_n=exclude_n)
        primary_job = _is_primary_r2(label, prio)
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
                if mode == "strategic" and not primary_job and r2_pct <= 0.03 and i > 0:
                    break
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
                if max_slots is not None and len(raw) >= max_slots:
                    break
            if max_slots is not None and len(raw) >= max_slots:
                break
        if max_slots is not None and len(raw) >= max_slots:
            break

    raw.sort(key=lambda x: (x[0], x[1]["r2"], x[1]["c1"]))
    slots = [s for _, s in raw]
    if max_slots is not None and len(slots) > max_slots:
        slots = cap_slots_diverse(slots, max_slots)
    else:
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
