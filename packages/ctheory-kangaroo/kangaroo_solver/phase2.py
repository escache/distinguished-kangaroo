"""Phase 2: resolve Δ2 ∈ [0, R2²) → feasible R1 for puzzle range."""

from __future__ import annotations

from typing import Iterator

from .ctheory import int_cbrt, r1_puzzle_feasible


def feasible_r1_interval(k_lo: int, k_hi: int) -> tuple[int, int] | None:
    """
    R1 values where ∃(C1,D1): k = R1³ + C1·R1² + D1 lies in [k_lo, k_hi].

    min_k(R1) = R1³; max_k(R1) = R1³ + 3·R1² − 1 (C1=2, D1=R1²−1).
    """
    if k_lo > k_hi:
        return None

    r1_hi = int_cbrt(k_hi)
    while (r1_hi + 1) ** 3 <= k_hi:
        r1_hi += 1
    while r1_hi > 0 and r1_hi**3 > k_hi:
        r1_hi -= 1
    if r1_hi < 1:
        return None

    lo_b, hi_b = 1, r1_hi
    r1_lo = r1_hi + 1
    while lo_b <= hi_b:
        mid = (lo_b + hi_b) // 2
        max_k = mid**3 + 3 * mid * mid - 1
        if max_k >= k_lo:
            r1_lo = mid
            hi_b = mid - 1
        else:
            lo_b = mid + 1

    if r1_lo > r1_hi:
        return None
    return r1_lo, r1_hi


def feasible_delta2_interval(
    r2: int,
    c2: int,
    k_lo: int,
    k_hi: int,
) -> tuple[int, int] | None:
    """Δ2 values for fixed (R2,C2) that yield puzzle-feasible R1."""
    bounds = feasible_r1_interval(k_lo, k_hi)
    if bounds is None:
        return None
    r1_lo, r1_hi = bounds
    base = r2**3 + c2 * r2**2
    limit = r2 * r2
    if limit <= 0:
        return None

    d_lo = max(0, r1_lo - base)
    d_hi = min(limit - 1, r1_hi - base)
    if d_lo > d_hi:
        return None
    return d_lo, d_hi


def enumerate_feasible_delta2(
    r2: int,
    c2: int,
    k_lo: int,
    k_hi: int,
    *,
    stride: int = 1,
    max_results: int | None = None,
    hints: tuple[int, ...] = (),
    hints_only: bool = False,
) -> Iterator[tuple[int, int]]:
    """
    Yield (Δ2, R1) pairs passing puzzle-range feasibility (Phase 2).

    hints are tried first (e.g. TRAILING Δ2) when they fall inside the feasible interval.
    hints_only=True: yield only hinted Δ2 (no range scan) — focus/GPU strategic path.
    stride>1 subsamples for wider tiers; focus tier uses stride=1.
    """
    bounds = feasible_delta2_interval(r2, c2, k_lo, k_hi)
    if bounds is None:
        return
    d_lo, d_hi = bounds
    base = r2**3 + c2 * r2**2
    stride = max(1, stride)
    count = 0
    seen: set[int] = set()

    for hint in hints:
        if hint < d_lo or hint > d_hi or hint in seen:
            continue
        r1 = base + hint
        if not r1_puzzle_feasible(r1, k_lo, k_hi):
            continue
        seen.add(hint)
        yield hint, r1
        count += 1
        if max_results is not None and count >= max_results:
            return

    if hints_only:
        return

    for delta2 in range(d_lo, d_hi + 1, stride):
        if delta2 in seen:
            continue
        r1 = base + delta2
        if not r1_puzzle_feasible(r1, k_lo, k_hi):
            continue
        seen.add(delta2)
        yield delta2, r1
        count += 1
        if max_results is not None and count >= max_results:
            return


def phase2_stride_for_tier(r2: int, r2_pct: float) -> int:
    """Coarser Δ2 sampling for wider R2 tiers."""
    if r2_pct <= 0:
        return 1
    if r2_pct <= 0.01:
        return max(1, r2 // 200)
    if r2_pct <= 0.03:
        return max(1, r2 // 100)
    return max(1, r2 // 50)


def count_feasible_delta2(
    r2: int,
    c2: int,
    k_lo: int,
    k_hi: int,
    *,
    stride: int = 1,
) -> int:
    bounds = feasible_delta2_interval(r2, c2, k_lo, k_hi)
    if bounds is None:
        return 0
    d_lo, d_hi = bounds
    return (d_hi - d_lo) // max(1, stride) + 1
