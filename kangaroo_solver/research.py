"""
C-Theory search priorities derived from distinguished-kangaroo backtest (83 keys).

Phase 0/1: S3 level-3 lattice  R2 = S3³ + γ3·S3² + δ3
Phase 2:    Δ2 enumeration (see kangaroo_solver.phase2)
"""

from __future__ import annotations

import functools
from dataclasses import dataclass
from decimal import Decimal, getcontext

from .ctheory import (
    C1_VALUES,
    C2_VALUES,
    G3_VALUES,
    G4_VALUES,
    G5_VALUES,
    TRAILING_138,
    decompose_full,
    decompose_level1,
    decompose_level2,
    decompose_level3,
    decompose_level4,
    estimate_delta2,
    fused_r2,
    iter_r2_from_g3_band,
    r1_puzzle_feasible,
    r2_from_level3,
    r2_linreg,
    r2_pn_weighted,
    r2_search_window,
    s3_deterministic,
    s4_deterministic,
    s5_deterministic,
)
from .phase2 import feasible_delta2_interval, feasible_r1_interval, phase2_stride_for_tier

# Strategic Δ2 probes per (R2,C2) — not full R2² scan (infeasible at N≥130).
DEFAULT_DELTA2_HINTS_MAX = 16
C1_ORDER_GLOBAL = (0, 2, 1)  # {0:28, 2:28, 1:24}
C2_ORDER_GLOBAL = (0, 1, 2)  # {0:32, 1:24, 2:19}

# N≥105 tier (closest solved neighbors to #135)
C1_ORDER_HIGH = (0, 1, 2)
C2_ORDER_HIGH = (0, 2, 1)  # C2=0 in 3/6; C2=2 in 2/6
C2_ORDER_130 = (0, 1, 2)  # #125, #130, #135 all use C2=0
C1_ORDER_130 = (0, 1, 2)  # #135 had C1=0 (like #125); #130 had C1=2 — don't bias to 2

# Empirical Δ2/R2² ratios from solved keys N=105–130 (high precision for blind hunt).
_DELTA2_RATIO_OFFSETS = (0, -1, 1, -2, 2, -10, 10, -100, 100, -1000, 1000)


def _load_high_n_delta2_ratios(exclude_n: int | None = None) -> tuple[Decimal, ...]:
    """Calibrate exact Δ2/R2² from solved pubkey puzzles N=105–135."""
    from .puzzle_db import load_puzzles

    getcontext().prec = 50
    ratios: list[Decimal] = []
    for p in sorted(load_puzzles(), key=lambda x: x.number):
        if (
            not p.private_key
            or p.number < 105
            or p.number > 135
            or p.number == exclude_n
        ):
            continue
        k = int(p.private_key, 16)
        r1, _, _ = decompose_level1(k)
        r2, _, d2 = decompose_level2(r1)
        lim = r2 * r2
        if lim > 0:
            ratios.append(Decimal(d2) / Decimal(lim))
    return tuple(ratios)


HIGH_N_DELTA2_RATIOS: tuple[Decimal, ...] = _load_high_n_delta2_ratios()


@functools.lru_cache(maxsize=None)
def high_n_delta2_ratios(exclude_n: int | None = None) -> tuple[Decimal, ...]:
    """Return high-N Δ2/R2² ratios, optionally leaving out puzzle ``exclude_n``."""
    return _load_high_n_delta2_ratios(exclude_n)


def _load_high_n_d1_ratios(exclude_n: int | None = None) -> tuple[tuple[int, float], ...]:
    """(N, D1/R1²) from solved pubkey puzzles N=105–135."""
    from .puzzle_db import load_puzzles

    out: list[tuple[int, float]] = []
    for p in sorted(load_puzzles(), key=lambda x: x.number):
        if (
            not p.private_key
            or p.number < 105
            or p.number > 135
            or p.number == exclude_n
        ):
            continue
        k = int(p.private_key, 16)
        r1, _, d1 = decompose_level1(k)
        lim = r1 * r1
        if lim > 0:
            out.append((p.number, d1 / lim))
    return tuple(out)


HIGH_N_D1_RATIOS: tuple[tuple[int, float], ...] = _load_high_n_d1_ratios()


@functools.lru_cache(maxsize=None)
def high_n_d1_ratios(exclude_n: int | None = None) -> tuple[tuple[int, float], ...]:
    """Return high-N D1/R1² ratios, optionally leaving out puzzle ``exclude_n``."""
    return _load_high_n_d1_ratios(exclude_n)


def d1_linreg_ratio(n: int, exclude_n: int | None = None) -> float | None:
    """Linear regression of D1/R1² vs N from solved keys N=105–130."""
    ratios = high_n_d1_ratios(exclude_n)
    if not ratios:
        return None
    ns = [row[0] for row in ratios]
    rs = [row[1] for row in ratios]
    n_mean = sum(ns) / len(ns)
    r_mean = sum(rs) / len(rs)
    den = sum((ns[i] - n_mean) ** 2 for i in range(len(ns)))
    if den == 0:
        return r_mean
    slope = sum((ns[i] - n_mean) * (rs[i] - r_mean) for i in range(len(ns))) / den
    return slope * n + (r_mean - slope * n_mean)


def sequence_d1_gap5_predict(n: int, r1: int) -> int | None:
    """Extrapolate D1 from the N−5 neighbor scaled by (R1/R1₋₅)²."""
    from .puzzle_db import get_puzzle

    p5 = get_puzzle(n - 5)
    if not p5 or not p5.private_key:
        return None
    r1_5, _, d1_5 = decompose_level1(int(p5.private_key, 16))
    if r1_5 <= 0:
        return None
    return int(d1_5 * (r1 / r1_5) ** 2)


def strategic_d1_centers(
    r1: int,
    n: int,
    exclude_n: int | None = None,
) -> tuple[tuple[int, str], ...]:
    """
    Priority-ordered D1 centers for Phase-3 windowing (N≥105).

    Linreg ratio hits #130 at ±5%; gap5 is secondary at ±10%.
    """
    r1_sq = r1 * r1
    out: list[tuple[int, str]] = []
    seen: set[int] = set()

    def add(center: int, label: str) -> None:
        center = max(0, min(r1_sq - 1, center))
        if center not in seen:
            seen.add(center)
            out.append((center, label))

    lr = d1_linreg_ratio(n, exclude_n)
    if lr is not None:
        add(int(lr * r1_sq), "d1_linreg")

    g5 = sequence_d1_gap5_predict(n, r1)
    if g5 is not None:
        add(g5, "d1_gap5")

    for _n, ratio in reversed(high_n_d1_ratios(exclude_n)):
        if _n >= n - 10:
            add(int(ratio * r1_sq), f"d1_n{_n}")

    return tuple(out)


def c1_search_order(n: int) -> tuple[int, ...]:
    if n >= 130:
        return C1_ORDER_130
    return C1_ORDER_HIGH if n >= 105 else C1_ORDER_GLOBAL


def c2_search_order(n: int) -> tuple[int, ...]:
    if n >= 130:
        return C2_ORDER_130
    if n >= 105:
        return C2_ORDER_HIGH
    return C2_ORDER_GLOBAL


def c2_focus_order(n: int) -> tuple[int, ...]:
    """C2 values for focus-tier GPU export. N≥130 solved neighbors all use C2=0."""
    if n >= 130:
        return (0,)
    return c2_search_order(n)


def sequence_delta2_gap5_predict(n: int, r2: int, c2: int) -> int | None:
    """Extrapolate Δ2 from the N−5 neighbor (scaled by (R2/R2₋₅)²).

    When the neighbor's C2 differs, fall back to the neighbor's Δ2/R2² ratio.
    """
    from .puzzle_db import get_puzzle

    p5 = get_puzzle(n - 5)
    if not p5 or not p5.private_key:
        return None
    r1_5, _, _ = decompose_level1(int(p5.private_key, 16))
    r2_5, c2_5, d2_5 = decompose_level2(r1_5)
    if r2_5 <= 0:
        return None
    limit = max(1, r2 * r2)
    if c2_5 == c2:
        scaled = int(d2_5 * (r2 / r2_5) ** 2)
    else:
        scaled = int((d2_5 / (r2_5 * r2_5)) * limit)
    return max(0, min(limit - 1, scaled))


def strategic_delta2_hints(
    r2: int,
    c2: int,
    k_lo: int,
    k_hi: int,
    n: int,
    exclude_n: int | None = None,
) -> tuple[int, ...]:
    """
    Priority-ordered Δ2 candidates for Phase 2 before any full scan.

    For the correct (R2, C2), true Δ2 is a single value; this set covers
    TRAILING metadata, neighbor ratios, range midpoint estimate, and band landmarks.
    """
    limit = max(1, r2 * r2)
    base = r2**3 + c2 * r2**2
    est = estimate_delta2(r2, c2, k_lo, k_hi)

    # Priority tiers — earlier groups win when capped (DEFAULT_DELTA2_HINTS_MAX).
    tiers: list[list[int]] = []

    tr2, tc2, td2 = trailing_decomp()
    if r2 == tr2 and c2 == tc2:
        tiers.append([td2])

    if n >= 105:
        pred = sequence_delta2_gap5_predict(n, r2, c2)
        if pred is not None:
            tiers.append([pred])
            tiers.append([pred + off for off in (-1000, 1000, -10_000, 10_000)])

    tiers.append([est])

    if n >= 105:
        lim_d = Decimal(limit)
        centers = [int(lim_d * ratio) for ratio in high_n_delta2_ratios(exclude_n)]
        tiers.append(centers)
        ratio_offs: list[int] = []
        for center in centers:
            for off in _DELTA2_RATIO_OFFSETS:
                if off:
                    ratio_offs.append(center + off)
        tiers.append(ratio_offs)

    r1iv = feasible_r1_interval(k_lo, k_hi)
    if r1iv:
        r1_lo, r1_hi = r1iv
        tiers.append([r1 - base for r1 in (r1_lo, r1_hi, (r1_lo + r1_hi) // 2)])

    for off in (-10_000, 10_000, -1_000, 1_000, -100, 100):
        tiers.append([est + off])

    # Band landmarks last — Δ2=0 from R1_lo is a weak guess when gap-5 predict exists.
    tiers.append([0, limit // 2, limit - 1, limit // 4, (3 * limit) // 4])

    bounds = feasible_delta2_interval(r2, c2, k_lo, k_hi)
    if bounds is None:
        return ()
    d_lo, d_hi = bounds

    seen: set[int] = set()
    out: list[int] = []
    for group in tiers:
        for d in group:
            d = max(0, min(limit - 1, d))
            if d_lo <= d <= d_hi and d not in seen:
                seen.add(d)
                out.append(d)

    if n >= 105:
        pred = sequence_delta2_gap5_predict(n, r2, c2)
        if pred is not None and pred in out and 0 in out and pred != 0:
            out = [d for d in out if d != 0]
            out.append(0)
    return tuple(out)


def trailing_decomp() -> tuple[int, int, int]:
    r1, _, _ = decompose_level1(TRAILING_138)
    return decompose_level2(r1)


def trailing_prime_hypothesis() -> tuple[int, int, int, int]:
    """Highest-confidence single slot: TRAILING (R2,C2,Δ2) + C1=2."""
    tr2, tc2, td2 = trailing_decomp()
    d = decompose_full(TRAILING_138)
    return tr2, tc2, td2, d.c1


def trailing_level3() -> tuple[int, int, int, int]:
    """TRAILING R2 as (S3, γ3, δ3, R2)."""
    tr2, _, _ = trailing_decomp()
    s3, g3, d3 = decompose_level3(tr2)
    return s3, g3, d3, tr2


def trailing_full_chain() -> dict[str, int]:
    """Full 5-level decomposition chain for TRAILING_138."""
    d = decompose_full(TRAILING_138)
    return d.as_dict()


def sequence_g4_bands(n: int) -> tuple[int, ...]:
    """
    γ4 band priorities from N=75–130 sequence.

    γ4 resets when S4 bumps (N=85: S4 1→2, g4 resets 6→0; N=130: S4 2→3, g4 resets 4→0).
    For #135 with S4=3 and S3=31, only g4=0 (δ4=4) is valid.
    """
    if n >= 130:
        return (0,)
    if n >= 85:
        return (0, 1, 2, 3, 4)
    return G4_VALUES


def sequence_g5_for_s4(n: int) -> int:
    """Deterministic γ5 from S4 anchor: S4 = S5³ + γ5·S5² when S5=1."""
    s4 = s4_deterministic(n)
    s5 = s5_deterministic(n)
    if s5 == 0:
        return 0
    return (s4 - s5**3) // (s5 * s5)


def sequence_g3_bands(n: int) -> tuple[int, ...]:
    """
    γ3 band priorities from N=75–130 sequence.

    #125→#130 stepped γ3: 1→2. For #135 prioritize γ3∈{1,2} (FUSED + TRAILING bands).
    """
    if n >= 130:
        return (2, 1, 3)
    if n >= 105:
        return (2, 1, 0, 3)
    return G3_VALUES


def sequence_r2_gap5_predict(n: int) -> int | None:
    """R2 ≈ R2(N-5) × R2(N-5)/R2(N-10) from solved neighbors."""
    from .puzzle_db import get_puzzle

    p5 = get_puzzle(n - 5)
    p10 = get_puzzle(n - 10)
    if not p5 or not p10 or not p5.private_key or not p10.private_key:
        return None
    r1_5, _, _ = decompose_level1(int(p5.private_key, 16))
    r1_10, _, _ = decompose_level1(int(p10.private_key, 16))
    r2_5, _, _ = decompose_level2(r1_5)
    r2_10, _, _ = decompose_level2(r1_10)
    if r2_10 == 0:
        return None
    return int(r2_5 * r2_5 / r2_10)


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
    include_trailing: bool = True,
) -> list[tuple[int, int, str]]:
    """
    Phase 0/1: R2 candidates from S4→S3→R2 cubic lattice.

    full_bands=False (focus): band edges/centers + sequence anchors.
    full_bands=True: entire γ3 bands (S3² values per band).
    """
    s3 = s3_deterministic(n)
    s4 = s4_deterministic(n)
    s3_sq = s3 * s3
    base = s3**3
    if g3_bands is None:
        g3_bands = sequence_g3_bands(n) if n >= 105 else G3_VALUES

    out: list[tuple[int, int, str]] = []
    seen: set[int] = set()

    if n == 135:
        gap_pred = sequence_r2_gap5_predict(n)
        extras: list[tuple[int, int, str]] = []
        if include_trailing:
            _, tg3, _, tr2 = trailing_level3()
            extras.append((0, tr2, f"trailing_g3={tg3}"))
        if gap_pred:
            extras.append((0 if not include_trailing else 2, gap_pred, "gap5_predict"))
        extras.append((1 if not include_trailing else 4, int(fused_r2(n)), "fused"))
        for prio, r2, label in extras:
            if r2 > 0 and r2 not in seen:
                seen.add(r2)
                out.append((prio, r2, label))

    for g3 in g3_bands:
        band_base = base + g3 * s3_sq
        if full_bands:
            for r2 in iter_r2_from_g3_band(n, g3, s3):
                if r2 not in seen:
                    seen.add(r2)
                    out.append((5 + g3, r2, f"s4={s4}_g3={g3}"))
        else:
            center = band_base + s3_sq // 2
            for r2 in (band_base, center, band_base + s3_sq - 1):
                if r2 > 0 and r2 not in seen:
                    seen.add(r2)
                    out.append((3 + g3, r2, f"s4={s4}_g3={g3}"))

    out.sort(key=lambda x: (x[0], x[1]))
    return out


def research_r2_anchors(
    n: int,
    pct: float,
    *,
    anchors_only: bool = False,
    use_s3: bool = True,
    include_trailing: bool = True,
) -> list[tuple[int, int, str]]:
    """
    Priority-ordered R2 hypotheses from S3 lattice + FUSED models.
    Lower priority number = tried first.

    Model predictions (FUSED, gap5, linreg) rank above S3 band edges so capped
    GPU slot lists still cover the highest-confidence R2 values.
    """
    fused, lo, hi = r2_search_window(n, pct)
    fused_i = int(fused)
    anchors: list[tuple[int, int, str]] = []

    gap_pred = sequence_r2_gap5_predict(n)
    if gap_pred:
        anchors.append((0, gap_pred, "gap5_predict"))
    anchors.append((1, fused_i, "fused"))
    anchors.append((2, int(r2_pn_weighted(n)), "pn_weighted"))
    anchors.append((3, int(r2_linreg(n)), "linreg"))

    if use_s3:
        # Full γ3 bands only at wide tier — otherwise they flood capped slot lists.
        for prio, r2, label in research_r2_s3_anchors(
            n, full_bands=pct >= 0.05, include_trailing=include_trailing,
        ):
            anchors.append((prio + 10, r2, label))

    seen: set[int] = set()
    out: list[tuple[int, int, str]] = []
    for prio, r2, label in sorted(anchors, key=lambda x: (x[0], x[1])):
        if r2 > 0 and r2 not in seen:
            seen.add(r2)
            out.append((prio, r2, label))

    if anchors_only:
        out.sort(key=lambda x: (x[0], x[1]))
        return out

    window_center = int(r2_linreg(n))
    max_dist = max(window_center - lo, hi - window_center, fused_i - lo, hi - fused_i)
    for dist in range(max_dist + 1):
        candidates = [window_center] if dist == 0 else [window_center - dist, window_center + dist]
        if dist > 0:
            candidates.extend([fused_i - dist, fused_i + dist])
        for r2 in candidates:
            if lo <= r2 <= hi and r2 not in seen:
                seen.add(r2)
                out.append((20 + abs(r2 - window_center), r2, "fused_window"))

    band = trailing_band_width(pct)
    if include_trailing and n == 135 and band > 0:
        tr2, _, _ = trailing_decomp()
        for r2 in range(tr2 - band, tr2 + band + 1):
            if r2 > 0 and r2 not in seen:
                seen.add(r2)
                out.append((15 + abs(r2 - tr2), r2, "trailing_band"))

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
            n,
            max(pct, 0.001),
            anchors_only=anchors_only,
            use_s3=use_s3,
            include_trailing=include_trailing,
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


def build_research_jobs_csp(
    n: int,
    *,
    narrowing: str = "two_phase",
    max_slots: int = 96,
    max_delta2: int = DEFAULT_DELTA2_HINTS_MAX,
) -> tuple[list[tuple[int, int, int, str]], dict]:
    """CSP-backed job list with prune statistics (drop-in for ``build_research_jobs``)."""
    from .csp import CSPConfig, build_hunt_jobs_csp

    jobs, stats = build_hunt_jobs_csp(
        CSPConfig(
            puzzle=n,
            narrowing=narrowing,
            max_slots=max_slots,
            max_delta2=max_delta2,
        )
    )
    return jobs, stats.as_dict()


def phase2_stride(n: int, r2: int, pct: float) -> int:
    return phase2_stride_for_tier(r2, pct)


@functools.lru_cache(maxsize=32)
def enumerate_feasible_r2_lattice(n: int) -> tuple[int, ...]:
    """
    Tier I: all puzzle-feasible R2 from deterministic S anchors + (γ,δ) bands.

    For #135 returns 2,429 values in [30,339, 32,767]. No TRAILING metadata.
    """
    from .puzzle_db import get_puzzle

    p = get_puzzle(n)
    if not p:
        return ()
    k_lo, k_hi = p.range_min, p.range_max
    s5a = s5_deterministic(n)
    s4a = s4_deterministic(n)
    s3a = s3_deterministic(n)

    feasible: set[int] = set()
    for g5 in G5_VALUES:
        for d5 in range(s5a * s5a):
            s4 = s5a**3 + g5 * s5a * s5a + d5
            if s4 != s4a:
                continue
            for g4 in G4_VALUES:
                for d4 in range(s4 * s4):
                    s3 = s4**3 + g4 * s4 * s4 + d4
                    if s3 != s3a:
                        continue
                    for g3 in G3_VALUES:
                        for d3 in range(s3a * s3a):
                            r2 = r2_from_level3(s3a, g3, d3)
                            for c2 in C2_VALUES:
                                iv = feasible_delta2_interval(r2, c2, k_lo, k_hi)
                                if iv is None:
                                    continue
                                d_lo, d_hi = iv
                                d_mid = (d_lo + d_hi) // 2
                                r1 = r2**3 + c2 * r2**2 + d_mid
                                if r1_puzzle_feasible(r1, k_lo, k_hi):
                                    feasible.add(r2)
                                    break
    return tuple(sorted(feasible))


def rank_feasible_r2_by_fused(
    n: int,
    *,
    fused_weights: dict[str, float] | None = None,
) -> list[dict[str, int | float]]:
    """
    Order feasible R2 by |R2 − FUSED| ascending (Tier I search order).

    Returns one row per feasible R2 with rank, distance, and pct from FUSED.
    """
    fused = fused_r2(n, weights=fused_weights)
    ranked = sorted(enumerate_feasible_r2_lattice(n), key=lambda r: (abs(r - fused), r))
    out: list[dict[str, int | float]] = []
    for i, r2 in enumerate(ranked, start=1):
        dist = abs(r2 - fused)
        out.append({
            "rank": i,
            "r2": r2,
            "fused_distance": dist,
            "fused_distance_pct": round(100 * dist / fused, 4),
        })
    return out


def fused_ranked_r2_jobs(n: int, *, max_r2: int | None = None) -> list[tuple[int, int, str]]:
    """
    Hunt jobs ordered by FUSED distance: (prio, r2, label).

    prio = rank − 1 so nearest-FUSED R2 is tried first. TRAILING is not prioritized.
    """
    rows = rank_feasible_r2_by_fused(n)
    if max_r2 is not None:
        rows = rows[:max_r2]
    return [(int(r["rank"]) - 1, int(r["r2"]), f"fused_rank_{r['rank']}") for r in rows]


@dataclass(frozen=True)
class SearchNarrowing:
    """
    Tier I filters that shrink the feasible R2 lattice (not reorder only).

    All filters are optional; unset fields impose no constraint.
    """

    fused_pct: float | None = None  # LOO-backed FUSED window (e.g. 0.01 = ±1%)
    gamma3_allow: tuple[int, ...] | None = None  # e.g. (1, 2) from sequence
    gamma3_exclude: tuple[int, ...] = (3,)  # g3=3 has 0 overlap with FUSED ±3%
    label: str = "custom"

    def describe(self) -> str:
        parts: list[str] = []
        if self.gamma3_allow:
            parts.append(f"γ3∈{self.gamma3_allow}")
        if self.gamma3_exclude and (
            self.gamma3_allow is None or any(g not in self.gamma3_allow for g in self.gamma3_exclude)
        ):
            parts.append(f"exclude γ3∈{self.gamma3_exclude}")
        if self.fused_pct is not None:
            parts.append(f"FUSED±{self.fused_pct * 100:.0f}%")
        return ", ".join(parts) if parts else "none"


# Presets validated in analyze_search_narrowing / backtest snapshots.
NARROW_PRESETS: dict[str, SearchNarrowing] = {
    "full": SearchNarrowing(gamma3_exclude=(), label="full lattice"),
    "drop_g3_3": SearchNarrowing(gamma3_exclude=(3,), label="exclude γ3=3 band"),
    "gamma3_seq": SearchNarrowing(
        gamma3_allow=(1, 2),
        gamma3_exclude=(),
        label="γ3∈{1,2} sequence bands",
    ),
    "fused_3pct": SearchNarrowing(fused_pct=0.03, gamma3_exclude=(3,), label="FUSED±3%"),
    "fused_1pct": SearchNarrowing(
        fused_pct=0.01,
        gamma3_exclude=(3,),
        label="FUSED±1% LOO quick window",
    ),
    "fused_cov": SearchNarrowing(
        fused_pct=0.02,
        gamma3_exclude=(3,),
        label="FUSED±2% (LOO-covered)",
    ),
    "gamma3_1": SearchNarrowing(
        gamma3_allow=(1,),
        gamma3_exclude=(),
        label="γ3=1 band only",
    ),
}

# Composite strategies (not expressible as a single SearchNarrowing).
NARROW_STRATEGIES: tuple[str, ...] = ("two_phase",)


def two_phase_narrow_r2(
    n: int,
    *,
    fused_weights: dict[str, float] | None = None,
) -> tuple[int, ...]:
    """
    Two-phase Tier I narrowing for #135-scale puzzles.

    Phase 1: γ3=1 band ∩ FUSED±1% (626 R2 at N=135) — FUSED-centered.
    Phase 2: γ3=2 band ∩ FUSED±3% minus phase 1 (569 R2) — TRAILING band coverage.

    LOO on N≥75: 6/12 vs fused_1pct 4/12; includes R2=32,003 at rank ~627.
    """
    fused = fused_r2(n, weights=fused_weights)
    phase1 = apply_r2_narrowing(
        enumerate_feasible_r2_lattice(n),
        n,
        NARROW_PRESETS["fused_1pct"],
        fused,
    )
    phase2_pool = set(
        apply_r2_narrowing(
            enumerate_feasible_r2_lattice(n),
            n,
            SearchNarrowing(gamma3_allow=(2,), fused_pct=0.03, gamma3_exclude=()),
            fused,
        )
    )
    phase2_only = tuple(
        sorted(phase2_pool - set(phase1), key=lambda r: (abs(r - fused), r))
    )
    return phase1 + phase2_only


def resolve_narrowed_r2(n: int, preset: str) -> tuple[int, ...]:
    """Resolve a preset or strategy name to an ordered/narrowed R2 tuple."""
    if preset in NARROW_STRATEGIES:
        if preset == "two_phase":
            return two_phase_narrow_r2(n)
        raise ValueError(f"unknown strategy {preset!r}")
    if preset not in NARROW_PRESETS:
        raise ValueError(f"unknown preset {preset!r}")
    return narrow_feasible_r2_lattice(n, NARROW_PRESETS[preset])


def loo_narrowing_hits(resolver) -> tuple[int, int]:
    """Leave-one-out: fraction of solved N≥75 keys whose R2 survives narrowing."""
    from .puzzle_db import load_puzzles

    hits = total = 0
    for p in load_puzzles():
        if not p.private_key or p.number < 75:
            continue
        d = decompose_full(int(p.private_key, 16))
        total += 1
        if d.r2 in set(resolver(p.number)):
            hits += 1
    return hits, total


def apply_r2_narrowing(
    r2_values: tuple[int, ...] | list[int],
    n: int,
    narrowing: SearchNarrowing,
    fused: float | None = None,
) -> tuple[int, ...]:
    """Filter R2 candidates; returns sorted tuple."""
    if fused is None:
        fused = fused_r2(n)
    out: list[int] = []
    for r2 in r2_values:
        _, g3, _ = decompose_level3(r2)
        if narrowing.gamma3_allow is not None and g3 not in narrowing.gamma3_allow:
            continue
        if narrowing.gamma3_exclude and g3 in narrowing.gamma3_exclude:
            continue
        if narrowing.fused_pct is not None:
            if abs(r2 - fused) / fused > narrowing.fused_pct:
                continue
        out.append(r2)
    return tuple(sorted(set(out)))


def narrow_feasible_r2_lattice(n: int, narrowing: SearchNarrowing) -> tuple[int, ...]:
    """Feasible lattice after Tier I narrowing filters."""
    full = enumerate_feasible_r2_lattice(n)
    return apply_r2_narrowing(full, n, narrowing)


def summarize_narrowing_ladder(n: int = 135) -> list[dict[str, int | str | float]]:
    """Report R2 counts and LOO hit rates — documents search-space shrinkage."""
    full_n = len(enumerate_feasible_r2_lattice(n))
    rows: list[dict[str, int | str | float]] = []
    all_presets = list(NARROW_PRESETS.keys()) + list(NARROW_STRATEGIES)
    for key in all_presets:
        narrowed = resolve_narrowed_r2(n, key)
        count = len(narrowed)
        hits, total = loo_narrowing_hits(lambda nn, k=key: resolve_narrowed_r2(nn, k))
        label = (
            NARROW_PRESETS[key].label
            if key in NARROW_PRESETS
            else "γ3=1 FUSED±1% then γ3=2 FUSED±3%"
        )
        rows.append({
            "preset": key,
            "label": label,
            "r2_count": count,
            "reduction_pct": round(100 * (1 - count / full_n), 1) if full_n else 0,
            "loo_hits": hits,
            "loo_total": total,
            "loo_pct": round(100 * hits / total, 1) if total else 0,
            "includes_trailing_32003": 32_003 in narrowed if n == 135 else None,
            "filters": NARROW_PRESETS[key].describe() if key in NARROW_PRESETS else "two-phase",
        })
    return rows


def rank_r2_list_by_fused(n: int, r2_values: tuple[int, ...] | list[int]) -> list[dict[str, int | float]]:
    """FUSED-ranked metadata rows for an explicit R2 list (preserves two-phase order if given)."""
    fused = fused_r2(n)
    out: list[dict[str, int | float]] = []
    for i, r2 in enumerate(r2_values, start=1):
        dist = abs(r2 - fused)
        _, g3, _ = decompose_level3(r2)
        out.append({
            "rank": i,
            "r2": r2,
            "gamma3": g3,
            "fused_distance": dist,
            "fused_distance_pct": round(100 * dist / fused, 4),
        })
    return out


def rank_narrowed_r2_by_fused(
    n: int,
    narrowing: SearchNarrowing,
) -> list[dict[str, int | float]]:
    """FUSED-ranked list after narrowing."""
    fused = fused_r2(n)
    ranked = sorted(
        narrow_feasible_r2_lattice(n, narrowing),
        key=lambda r: (abs(r - fused), r),
    )
    out: list[dict[str, int | float]] = []
    for i, r2 in enumerate(ranked, start=1):
        dist = abs(r2 - fused)
        _, g3, _ = decompose_level3(r2)
        out.append({
            "rank": i,
            "r2": r2,
            "gamma3": g3,
            "fused_distance": dist,
            "fused_distance_pct": round(100 * dist / fused, 4),
        })
    return out


def narrowed_r2_jobs(
    n: int,
    narrowing: SearchNarrowing | str,
    *,
    max_r2: int | None = None,
) -> list[tuple[int, int, str]]:
    """Hunt jobs from narrowed + FUSED-ranked R2 (preset name or SearchNarrowing)."""
    if isinstance(narrowing, str):
        r2_list = resolve_narrowed_r2(n, narrowing)
        tag = narrowing
    else:
        r2_list = narrow_feasible_r2_lattice(n, narrowing)
        tag = narrowing.label.replace(" ", "_")
    rows = rank_r2_list_by_fused(n, r2_list)
    if max_r2 is not None:
        rows = rows[:max_r2]
    return [(int(r["rank"]) - 1, int(r["r2"]), f"narrow_{tag}_{r['rank']}") for r in rows]
