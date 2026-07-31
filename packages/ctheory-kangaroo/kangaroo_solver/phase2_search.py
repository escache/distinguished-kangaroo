"""Phase 2: pubkey-guided Δ2 resolution before Phase 3 D1 kangaroo.

Δ2 alone is not an ECDLP target — there is no Q(Δ2) independent of R1 and C1.
Phase 2 therefore:
  1. Rank strategic Δ2 hints for each (R2, C2)
  2. Build Phase-3-ready candidates (R1, C1, Q, D1 interval) per hint
  3. Optionally run a light D1 kangaroo probe on Q to catch lucky hits early
  4. Hand surviving candidates to Phase 3 (full GPU D1 kangaroo)
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Iterator

from .ctheory import kangaroo_ops, phase3_q_from_r1, puzzle_bounded_d1, d1_window_bounds, reconstruct_k
from .research import strategic_d1_centers
from .phase2 import enumerate_feasible_delta2, feasible_delta2_interval
from .research import (
    DEFAULT_DELTA2_HINTS_MAX,
    build_research_jobs,
    c1_search_order,
    c2_focus_order,
    strategic_delta2_hints,
)
from .secp256k1 import verify_private_key
from .wrapped_kangaroo import d1_kangaroo, phase3_search


@dataclass(frozen=True)
class Phase2Candidate:
    """One validated (R2,C2,Δ2) → (R1,C1) branch ready for Phase 3."""

    puzzle: int
    r2: int
    c2: int
    delta2: int
    r1: int
    c1: int
    hint_rank: int
    pubkey: str
    q_hex: str
    d1_lo: int
    d1_hi: int
    d1_width_bits: int
    ops_bits: float
    r2_label: str = ""
    d1_label: str = "d1_full"

    def as_dict(self) -> dict:
        return asdict(self)


def build_phase2_candidates(
    n: int,
    r2: int,
    c2: int,
    *,
    pubkey: str,
    k_lo: int,
    k_hi: int,
    max_hints: int = DEFAULT_DELTA2_HINTS_MAX,
    c1: int | None = None,
    r2_label: str = "",
    primary_c1_only: bool | None = None,
    d1_pct: float = 0.05,
    d1_center: int | None = None,
) -> list[Phase2Candidate]:
    """
    Expand strategic Δ2 hints into Phase-3-ready candidates for pubkey-known puzzles.

    primary_c1_only: when True (default for n≥130), one candidate per Δ2 using best C1.
    """
    if primary_c1_only is None:
        primary_c1_only = n >= 130

    hints = strategic_delta2_hints(r2, c2, k_lo, k_hi, n)
    c1_values = (c1,) if c1 is not None else c1_search_order(n)
    if primary_c1_only and c1 is None:
        c1_values = (c1_search_order(n)[0],)

    out: list[Phase2Candidate] = []
    for rank, (delta2, r1) in enumerate(
        enumerate_feasible_delta2(
            r2, c2, k_lo, k_hi,
            hints=hints,
            hints_only=True,
            max_results=max_hints,
        )
    ):
        for c1_val in c1_values:
            d1_lo, d1_hi = puzzle_bounded_d1(r1, c1_val, k_lo, k_hi)
            if d1_lo > d1_hi:
                continue
            d1_label = "d1_full"
            if d1_pct > 0:
                center = d1_center
                if center is None:
                    centers = strategic_d1_centers(r1, n)
                    center = centers[0][0] if centers else (d1_lo + d1_hi) // 2
                    d1_label = centers[0][1] if centers else "d1_mid"
                else:
                    d1_label = "d1_custom"
                d1_lo, d1_hi = d1_window_bounds(r1, c1_val, k_lo, k_hi, center, d1_pct)
            width = d1_hi - d1_lo + 1
            q = phase3_q_from_r1(pubkey, r1, c1_val)
            out.append(
                Phase2Candidate(
                    puzzle=n,
                    r2=r2,
                    c2=c2,
                    delta2=delta2,
                    r1=r1,
                    c1=c1_val,
                    hint_rank=rank,
                    pubkey=pubkey,
                    q_hex=q,
                    d1_lo=d1_lo,
                    d1_hi=d1_hi,
                    d1_width_bits=width.bit_length(),
                    ops_bits=round(math.log2(kangaroo_ops(math.log2(max(width, 2)))), 2),
                    r2_label=r2_label,
                    d1_label=d1_label,
                )
            )
    return out


def phase2_probe(
    candidate: Phase2Candidate,
    *,
    probe_steps: int = 50_000,
    seed: int = 0,
) -> int | None:
    """Light Phase-3 kangaroo on Q — returns k if lucky hit within probe_steps."""
    if probe_steps <= 0:
        return None
    return d1_kangaroo(
        candidate.pubkey,
        candidate.r1,
        candidate.c1,
        candidate.d1_lo,
        candidate.d1_hi,
        max_wild_steps=probe_steps,
        seed=seed ^ (candidate.delta2 << 8),
    )


def _candidate_from_delta2(
    n: int,
    r2: int,
    c2: int,
    delta2: int,
    r1: int,
    rank: int,
    *,
    pubkey: str,
    k_lo: int,
    k_hi: int,
    r2_label: str,
    c1: int,
) -> Phase2Candidate | None:
    d1_lo, d1_hi = puzzle_bounded_d1(r1, c1, k_lo, k_hi)
    if d1_lo > d1_hi:
        return None
    width = d1_hi - d1_lo + 1
    return Phase2Candidate(
        puzzle=n,
        r2=r2,
        c2=c2,
        delta2=delta2,
        r1=r1,
        c1=c1,
        hint_rank=rank,
        pubkey=pubkey,
        q_hex=phase3_q_from_r1(pubkey, r1, c1),
        d1_lo=d1_lo,
        d1_hi=d1_hi,
        d1_width_bits=width.bit_length(),
        ops_bits=round(math.log2(kangaroo_ops(math.log2(max(width, 2)))), 2),
        r2_label=r2_label,
    )


def phase2_search_job(
    n: int,
    r2: int,
    c2: int,
    *,
    pubkey: str,
    k_lo: int,
    k_hi: int,
    max_hints: int = DEFAULT_DELTA2_HINTS_MAX,
    probe_steps: int = 0,
    full_steps: int | None = None,
    r2_label: str = "",
    seed: int = 0,
    window: int = 7,
    hints_only: bool = True,
    stride: int = 1,
    skip_underpowered_d1: bool = True,
) -> dict:
    """
    Resolve one (R2,C2) Phase-2 job against pubkey P.

    Tries strategic Δ2 hints in order; optional probe then full phase3_search per candidate.
    """
    from .ctheory import d1_kangaroo_required_ops, phase3_cpu_budget, phase3_mode

    hints = strategic_delta2_hints(r2, c2, k_lo, k_hi, n)
    phase2_runs = 0
    phase3_runs = 0
    primary_c1 = c1_search_order(n)[0]

    for rank, (delta2, r1) in enumerate(
        enumerate_feasible_delta2(
            r2, c2, k_lo, k_hi,
            stride=stride,
            hints=hints,
            hints_only=hints_only,
            max_results=max_hints,
        )
    ):
        phase2_runs += 1
        cand = _candidate_from_delta2(
            n, r2, c2, delta2, r1, rank,
            pubkey=pubkey, k_lo=k_lo, k_hi=k_hi, r2_label=r2_label, c1=primary_c1,
        )
        if cand is None:
            continue

        steps = full_steps
        if full_steps is None:
            _, steps = phase3_cpu_budget(r1, window)

        if skip_underpowered_d1 and phase3_mode(r1, n, window) == "d1":
            req = d1_kangaroo_required_ops(r1)
            if (steps or 0) < req // 100:
                phase3_runs += 1
                continue

        if probe_steps > 0:
            k = phase2_probe(cand, probe_steps=probe_steps, seed=seed)
            phase3_runs += 1
            if k is not None:
                return _solved_dict(cand, k, phase2_runs, phase3_runs, probe_only=True)

        hit = phase3_search(
            pubkey, cand.r1, k_lo, k_hi,
            max_wild_steps=steps,
            seed=seed ^ (cand.delta2 << 12) ^ (cand.c1 << 4),
            use_wrapped=True,
            window=window,
            n=n,
        )
        phase3_runs += 1
        if hit:
            k, c1_found, _ = hit
            return _solved_dict(
                cand, k, phase2_runs, phase3_runs, probe_only=False, c1_found=c1_found,
            )

    return {
        "status": "miss",
        "r2": r2,
        "c2": c2,
        "r2_label": r2_label,
        "phase2_candidates": phase2_runs,
        "phase3_runs": phase3_runs,
        "hints_tried": phase2_runs,
    }


def _solved_dict(
    cand: Phase2Candidate,
    k: int,
    phase2_runs: int,
    phase3_runs: int,
    *,
    probe_only: bool,
    c1_found: int | None = None,
) -> dict:
    verified = verify_private_key(k, cand.pubkey)
    return {
        "status": "SOLVED",
        "k": k,
        "verified": verified,
        "r2": cand.r2,
        "c2": cand.c2,
        "delta2": cand.delta2,
        "r1": cand.r1,
        "c1": c1_found if c1_found is not None else cand.c1,
        "hint_rank": cand.hint_rank,
        "r2_label": cand.r2_label,
        "phase2_candidates": phase2_runs,
        "phase3_runs": phase3_runs,
        "probe_only": probe_only,
    }


def iter_phase2_jobs(
    n: int,
    r2_pct: float,
    *,
    include_trailing: bool = True,
) -> Iterator[tuple[int, int, int, str]]:
    """Yield (prio, r2, c2, label) jobs for Phase 2."""
    c2_focus = c2_focus_order(n)
    for prio, r2, c2, label in build_research_jobs(n, r2_pct, include_trailing=include_trailing):
        if c2 in c2_focus:
            yield prio, r2, c2, label


def first_feasible_delta2(
    r2: int,
    c2: int,
    k_lo: int,
    k_hi: int,
    *,
    n: int = 135,
    stride: int = 1,
    max_hints: int = 1,
) -> int:
    """First strategic/feasible Δ2 for (R2,C2). Integer scan — not EC kangaroo."""
    hints = strategic_delta2_hints(r2, c2, k_lo, k_hi, n)
    for delta2, _ in enumerate_feasible_delta2(
        r2, c2, k_lo, k_hi,
        stride=stride,
        hints=hints,
        hints_only=True,
        max_results=max_hints,
    ):
        return delta2
    bounds = feasible_delta2_interval(r2, c2, k_lo, k_hi)
    return bounds[0] if bounds else 0
