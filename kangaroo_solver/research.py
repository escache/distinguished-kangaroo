"""
C-Theory search priorities derived from distinguished-kangaroo backtest (82 keys).

Phase 0/1: S3 level-3 lattice  R2 = S3³ + γ3·S3² + δ3
Phase 2:    Δ2 enumeration (see kangaroo_solver.phase2)
"""

from __future__ import annotations

from .ctheory import (
    C1_VALUES,
    C2_VALUES,
    G3_VALUES,
    TRAILING_138,
    decompose_level1,
    decompose_level2,
    decompose_level3,
    estimate_delta2,
    fused_r2,
    iter_r2_s3_band,
    r2_linreg,
    r2_pn_weighted,
    r2_search_window,
    s3_deterministic,
)
from .phase2 import feasible_delta2_interval, phase2_stride_for_tier

# Backtest coefficient frequencies (all 82 keys)
C1_ORDER_GLOBAL = (0, 2, 1)  # {0:28, 2:28, 1:24}
C2_ORDER_GLOBAL = (0, 1, 2)  # {0:32, 1:24, 2:19}

# N≥105 tier (closest solved neighbors to #135)
C1_ORDER_HIGH = (0, 1, 2)
C2_ORDER_HIGH = (0, 2, 1)  # C2=0 in 3/6; C2=2 in 2/6


def c1_search_order(n: int) -> tuple[int, ...]:
    return C1_ORDER_HIGH if n >= 105 else C1_ORDER_GLOBAL


def c2_search_order(n: int) -> tuple[int, ...]:
    return C2_ORDER_HIGH if n >= 105 else C2_ORDER_GLOBAL


def trailing_decomp() -> tuple[int, int, int]:
    r1, _, _ = decompose_level1(TRAILING_138)
    return decompose_level2(r1)


def trailing_level3() -> tuple[int, int, int, int]:
    """TRAILING R2 as (S3, γ3, δ3, R2)."""
    tr2, _, _ = trailing_decomp()
    s3, g3, d3 = decompose_level3(tr2)
    return s3, g3, d3, tr2


def trailing_band_width(pct: float) -> int:
    """±R2 band around TRAILING — skip for quick/focus to cut slot bloat."""
    if pct <= 0:
        return 0
    if pct <= 0.01:
        return 0
    if pct <= 0.03:
        return 100
    return 200


def research_r2_s3_anchors(
    n: int,
    *,
    g3_bands: tuple[int, ...] | None = None,
    full_bands: bool = False,
) -> list[tuple[int, int, str]]:
    """
    Phase 0/1: R2 candidates from S3 level-3 hierarchy.

    full_bands=False (focus): band centers + TRAILING exact R2.
    full_bands=True: entire γ3 bands (961 R2 per band).
    """
    s3 = s3_deterministic(n)
    s3_sq = s3 * s3
    base = s3**3
    if g3_bands is None:
        if n == 135:
            _, tg3, _, tr2 = trailing_level3()
            fused_g3 = (int(fused_r2(n)) - base) // s3_sq if s3_sq else 0
            g3_bands = tuple(dict.fromkeys((tg3, fused_g3, max(0, tg3 - 1), min(6, tg3 + 1))))
        else:
            g3_bands = G3_VALUES

    out: list[tuple[int, int, str]] = []
    seen: set[int] = set()

    if n == 135:
        tr2, _, _ = trailing_decomp()
        if tr2 not in seen:
            seen.add(tr2)
            s3t, g3t, d3t = decompose_level3(tr2)
            out.append((0, tr2, f"trailing_s3={s3t}_g3={g3t}_d3={d3t}"))

    for g3 in g3_bands:
        band_base = base + g3 * s3_sq
        if full_bands:
            for r2 in iter_r2_s3_band(n, g3):
                if r2 not in seen:
                    seen.add(r2)
                    out.append((5 + g3, r2, f"s3_g3={g3}"))
        else:
            center = band_base + s3_sq // 2
            for r2 in (band_base, center, band_base + s3_sq - 1):
                if r2 > 0 and r2 not in seen:
                    seen.add(r2)
                    out.append((3 + g3, r2, f"s3_g3={g3}_band"))

    out.sort(key=lambda x: (x[0], x[1]))
    return out


def research_r2_anchors(
    n: int,
    pct: float,
    *,
    anchors_only: bool = False,
    use_s3: bool = True,
) -> list[tuple[int, int, str]]:
    """
    Priority-ordered R2 hypotheses from S3 lattice + FUSED models.
    Lower priority number = tried first.
    """
    fused, lo, hi = r2_search_window(n, pct)
    fused_i = int(fused)
    anchors: list[tuple[int, int, str]] = []

    if use_s3:
        anchors.extend(research_r2_s3_anchors(n, full_bands=pct > 0.01))

    if n == 135:
        for label, val in (
            ("fused", fused_i),
            ("pn_weighted", int(r2_pn_weighted(n))),
            ("linreg", int(r2_linreg(n))),
        ):
            anchors.append((8, val, label))

    seen: set[int] = set()
    out: list[tuple[int, int, str]] = []
    for prio, r2, label in sorted(anchors, key=lambda x: x[0]):
        if r2 > 0 and r2 not in seen:
            seen.add(r2)
            out.append((prio, r2, label))

    if anchors_only:
        out.sort(key=lambda x: (x[0], x[1]))
        return out

    for r2 in range(lo, hi + 1):
        if r2 not in seen:
            seen.add(r2)
            dist = abs(r2 - fused_i)
            out.append((15 + dist, r2, "fused_window"))

    band = trailing_band_width(pct)
    if n == 135 and band > 0:
        tr2, _, _ = trailing_decomp()
        for r2 in range(tr2 - band, tr2 + band + 1):
            if r2 > 0 and r2 not in seen:
                seen.add(r2)
                out.append((12 + abs(r2 - tr2), r2, "trailing_band"))

    out.sort(key=lambda x: (x[0], x[1]))
    return out


def delta2_candidates(
    r2: int,
    c2: int,
    k_lo: int,
    k_hi: int,
    *,
    hint: int | None,
    deep: bool,
    stride: int = 1,
    max_results: int | None = None,
) -> list[int]:
    """
    Δ2 values for legacy probe mode.

    Prefer phase2.enumerate_feasible_delta2() for the full Phase-2 path.
    """
    from .phase2 import enumerate_feasible_delta2

    if stride == 1 and (deep or hint is None):
        interval = feasible_delta2_interval(r2, c2, k_lo, k_hi)
        if interval is not None:
            out = [
                d2
                for d2, _ in enumerate_feasible_delta2(
                    r2, c2, k_lo, k_hi, stride=1, max_results=max_results,
                )
            ]
            if out:
                return out

    if hint is not None:
        return [hint]

    base = r2**3 + c2 * r2**2
    limit = max(1, r2 * r2)
    primary = estimate_delta2(r2, c2, k_lo, k_hi)

    cands = [primary, 0]
    if deep:
        tr2, tc2, td2 = trailing_decomp()
        if r2 == tr2 and c2 == tc2:
            cands.insert(0, td2)
        for off in (-2, -1, 1, 2, -1000, 1000):
            cands.append(max(0, min(limit - 1, primary + off)))

    out: list[int] = []
    for d in cands:
        d = max(0, min(limit - 1, d))
        if d not in out:
            out.append(d)
    return out


def build_research_jobs(
    n: int,
    pct: float,
    *,
    include_trailing: bool = True,
    trailing_only: bool = False,
    use_s3: bool = True,
) -> list[tuple[int, int, int, str]]:
    """
    Return hunt jobs: (prio, r2, c2, label).

    Phase 2 resolves Δ2 per job via kangaroo_solver.phase2 — no Δ2 guessing here.
    """
    c2_order = c2_search_order(n)
    jobs: list[tuple[int, int, int, str]] = []
    seen: set[tuple[int, int]] = set()

    anchors_only = pct <= 0
    anchors = (
        research_r2_anchors(
            n, max(pct, 0.001), anchors_only=anchors_only, use_s3=use_s3,
        )
        if not trailing_only
        else []
    )

    if include_trailing or trailing_only:
        tr2, _, _ = trailing_decomp()
        for i, c2 in enumerate(c2_order):
            key = (tr2, c2)
            if key in seen:
                continue
            seen.add(key)
            jobs.append((i, tr2, c2, "trailing"))

    if trailing_only:
        jobs.sort(key=lambda x: (x[0], c2_order.index(x[2]) if x[2] in c2_order else 9))
        return jobs

    for prio, r2, label in anchors:
        for c2 in c2_order:
            key = (r2, c2)
            if key in seen:
                continue
            seen.add(key)
            c2_prio = prio + c2_order.index(c2)
            jobs.append((c2_prio, r2, c2, label))

    jobs.sort(key=lambda x: (x[0], x[1], c2_order.index(x[2]) if x[2] in c2_order else 9))
    return jobs


def phase2_stride(n: int, r2: int, pct: float) -> int:
    return phase2_stride_for_tier(r2, pct)
