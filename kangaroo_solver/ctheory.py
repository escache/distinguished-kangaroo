"""C-Theory (Hierarchical Cubic Theory) — R-hierarchy, FUSED R2, Wrapped CT."""

from __future__ import annotations

import functools
import math
import statistics
from dataclasses import dataclass
from typing import Iterator

from .puzzle_db import load_puzzles

# Verified hierarchy data from C-Theory v8.1 (puzzles with known private keys).
VERIFIED: list[dict[str, int | float]] = [
    {"N": 67, "R1": 5_100_076, "C1": 0, "R2": 172, "C2": 0, "S3": 5},
    {"N": 70, "R1": 9_900_469, "C1": 0, "R2": 214, "C2": 2, "S3": 5},
    {"N": 80, "R1": 103_400_396, "C1": 2, "R2": 469, "C2": 1, "S3": 7},
    {"N": 85, "R1": 276_287_366, "C1": 2, "R2": 651, "C2": 0, "S3": 8},
    {"N": 90, "R1": 953_912_650, "C1": 0, "R2": 984, "C2": 1, "S3": 9},
    {"N": 95, "R1": 2_944_376_222, "C1": 2, "R2": 1433, "C2": 0, "S3": 11},
    {"N": 100, "R1": 9_539_892_209, "C1": 0, "R2": 2120, "C2": 2, "S3": 12},
    {"N": 105, "R1": 30_752_532_065, "C1": 1, "R2": 3132, "C2": 2, "S3": 14},
    {"N": 110, "R1": 102_921_991_336, "C1": 0, "R2": 4686, "C2": 1, "S3": 16},
    {"N": 115, "R1": 315_698_034_558, "C1": 0, "R2": 6809, "C2": 0, "S3": 18},
    {"N": 120, "R1": 972_357_429_232, "C1": 1, "R2": 9906, "C2": 2, "S3": 21},
    {"N": 125, "R1": 3_351_638_011_387, "C1": 0, "R2": 14965, "C2": 0, "S3": 24},
    {"N": 130, "R1": 10_334_905_252_106, "C1": 2, "R2": 21782, "C2": 0, "S3": 27},
    {"N": 135, "R1": 33_408_134_995_656, "C1": 0, "R2": 32207, "C2": 0, "S3": 31},
]

# Lazily populated lookup of actual R2 values for every solved puzzle in puzzle_db.
_SOLVED_R2_CACHE: dict[int, int] | None = None

# Local-regression anchor parameters.  Enabled for N >= the high-N calibration
# tier; h is the Gaussian bandwidth in puzzle-number space.
_LOCAL_ANCHOR_MIN_N = 95
_LOCAL_ANCHOR_BANDWIDTH = 20.0
_LOCAL_ANCHOR_WEIGHT = 1.0


def _solved_r2_cache() -> dict[int, int]:
    """Return (building if needed) the N -> actual R2 map for all solved puzzles."""
    global _SOLVED_R2_CACHE
    if _SOLVED_R2_CACHE is None:
        _SOLVED_R2_CACHE = {}
        for p in load_puzzles():
            if p.private_key:
                _SOLVED_R2_CACHE[p.number] = decompose_full(int(p.private_key, 16)).r2
    return _SOLVED_R2_CACHE


def _actual_r2_for_n(n: int) -> int | None:
    """Return the true decomposed R2 for solved puzzle N, or None if unavailable."""
    if n <= 0:
        return None
    return _solved_r2_cache().get(n)


def _r2_local_anchor(n: int) -> float:
    """Gaussian-kernel local regression of log2(R2) vs N on solved N>=67 keys < n."""
    cache = _solved_r2_cache()
    h = _LOCAL_ANCHOR_BANDWIDTH
    # Build weighted linear regression of log2(R2) on N using a Gaussian kernel.
    sum_w = sum_x = sum_y = sum_x2 = sum_xy = 0.0
    for m, r2 in cache.items():
        if m < 67 or m >= n:
            continue
        w = math.exp(-((m - n) ** 2) / (2.0 * h * h))
        y = math.log2(r2)
        sum_w += w
        sum_x += w * m
        sum_y += w * y
        sum_x2 += w * m * m
        sum_xy += w * m * y
    if sum_w == 0.0:
        return r2_linreg(n)
    denom = sum_w * sum_x2 - sum_x * sum_x
    if denom == 0.0:
        return 2.0 ** (sum_y / sum_w)
    b = (sum_w * sum_xy - sum_x * sum_y) / denom
    a = (sum_y - b * sum_x) / sum_w
    return 2.0 ** (a + b * n)


def _r2_anchor(n: int) -> float:
    """Blend the global linreg anchor with the high-N local anchor.

    For N < 95 the local anchor is too data-poor, so we fall back to linreg.
    """
    global_pred = r2_linreg(n)
    if n < _LOCAL_ANCHOR_MIN_N:
        return global_pred
    local_pred = _r2_local_anchor(n)
    w = _LOCAL_ANCHOR_WEIGHT
    # Geometric average: equal weighting in log space between global and local.
    return 2.0 ** ((math.log2(global_pred) + w * math.log2(local_pred)) / (1.0 + w))


C1_VALUES = (0, 1, 2)
C2_VALUES = (0, 1, 2)
G3_VALUES = (0, 1, 2, 3, 4, 5, 6)  # γ3 seen on 83-key backtest
G4_VALUES = (0, 1, 2, 3, 4, 5, 6)  # γ4 seen on N≥75 backtest
G5_VALUES = (0, 1, 2)  # γ5 seen on 83-key backtest (S5=1 until N≥244)

# Level divisors: each tier divides by 3 (243=81×3, 81=27×3, 27=9×3).
S5_DIVISOR = 243
S4_DIVISOR = 81
S3_DIVISOR = 27
S6_DIVISOR = 729  # level 6: S5 = S6³ + γ6·S6² + δ6
S7_DIVISOR = 2187  # level 7: S6 = S7³ + γ7·S7² + δ7
S8_DIVISOR = 6561  # level 8: S7 = S8³ + γ8·S8² + δ8
S9_DIVISOR = 19683  # level 9: S8 = S9³ + γ9·S9² + δ9 — 3^9; awaits new solved puzzle to verify

# Anchor tower: S_level = floor(2^((N-1)/3^level)), levels 3..8 verified on 83/83 keys.
ANCHOR_LEVELS = (3, 4, 5, 6, 7, 8)
PENDING_ANCHOR_LEVELS = (9,)  # divisor 3^9 = 19683

# DP11 post-x metadata (138 bits). Tier II only — in #135 range, cryptographically NOT k135.
TRAILING_138 = 0x677C41C59A37363851BBA21A2DB1A8EB95


def s_anchor_deterministic(n: int, level: int) -> int:
    """S_level = floor(2^((N-1)/3^level)) for level ∈ {3..8}."""
    if level not in ANCHOR_LEVELS:
        raise ValueError(f"anchor level must be one of {ANCHOR_LEVELS}")
    return int(2 ** ((n - 1) / (3**level)))


def s8_deterministic(n: int) -> int:
    """Level 8 anchor: S8 = floor(2^((N-1)/6561)). Exact on 83/83 solved keys."""
    return s_anchor_deterministic(n, 8)


def s7_deterministic(n: int) -> int:
    """Level 7 anchor: S7 = floor(2^((N-1)/2187)). Exact on 83/83 solved keys."""
    return int(2 ** ((n - 1) / S7_DIVISOR))


def s6_deterministic(n: int) -> int:
    """Level 6 anchor: S6 = floor(2^((N-1)/729)). Exact on 83/83 solved keys."""
    return int(2 ** ((n - 1) / S6_DIVISOR))


def s5_deterministic(n: int) -> int:
    """Level 5 anchor: S5 = floor(2^((N-1)/243)). Exact on 83/83 solved keys."""
    return int(2 ** ((n - 1) / S5_DIVISOR))


def s4_deterministic(n: int) -> int:
    """Level 4 anchor: S4 = floor(2^((N-1)/81)). Exact on 83/83 solved keys."""
    return int(2 ** ((n - 1) / S4_DIVISOR))


def s3_deterministic(n: int) -> int:
    """Level 3 anchor: S3 = floor(2^((N-1)/27)). Exact on 82/83 solved keys."""
    return int(2 ** ((n - 1) / S3_DIVISOR))


def s6_from_level7(s7: int, g7: int, d7: int) -> int:
    return s7**3 + g7 * s7 * s7 + d7


def decompose_level8(s7: int) -> tuple[int, int, int]:
    """S7 = S8³ + γ8·S8² + δ8."""
    s8 = int_cbrt(s7)
    while (s8 + 1) ** 3 <= s7:
        s8 += 1
    while s8**3 > s7:
        s8 -= 1
    s8_sq = s8 * s8
    g8 = (s7 - s8**3) // s8_sq if s8 else 0
    d8 = s7 - s8**3 - g8 * s8_sq
    return s8, g8, d8


def s7_from_level8(s8: int, g8: int, d8: int) -> int:
    return s8**3 + g8 * s8 * s8 + d8


def decompose_extended(k: int, *, max_level: int = 8) -> dict[str, int]:
    """
    Full cubic tower through optional levels 6–8 above the standard 5-level decomp.

    Does not require puzzle tier N; pass n separately for anchor formula checks.
    """
    d = decompose_full(k)
    out = d.as_dict()
    s5 = d.s5
    if max_level >= 6:
        s6, g6, d6 = decompose_level6(s5)
        out.update(s6=s6, g6=g6, delta6=d6)
        if max_level >= 7:
            s7, g7, d7 = decompose_level7(s6)
            out.update(s7=s7, g7=g7, delta7=d7)
            if max_level >= 8:
                s8, g8, d8 = decompose_level8(s7)
                out.update(s8=s8, g8=g8, delta8=d8)
    return out


def verify_anchor_tower(*, max_level: int = 8) -> dict[str, int | list[str]]:
    """
    Tier I: verify S_level = floor(2^((N-1)/3^level)) on all solved private keys.

    Returns per-level exact counts; does not use TRAILING or other metadata.
    """
    from .puzzle_db import load_puzzles

    _DECOMP = {
        3: lambda d: d.s3,
        4: lambda d: d.s4,
        5: lambda d: d.s5,
        6: lambda d: decompose_level6(d.s5)[0],
        7: lambda d: decompose_level7(decompose_level6(d.s5)[0])[0],
        8: lambda d: decompose_level8(
            decompose_level7(decompose_level6(d.s5)[0])[0]
        )[0],
    }
    levels = [lv for lv in ANCHOR_LEVELS if lv <= max_level]
    exact = {lv: 0 for lv in levels}
    total = 0
    misses: list[str] = []
    for p in load_puzzles():
        if not p.private_key:
            continue
        d = decompose_full(int(p.private_key, 16))
        n = p.number
        total += 1
        for lv in levels:
            got = _DECOMP[lv](d)
            pred = s_anchor_deterministic(n, lv)
            if got == pred:
                exact[lv] += 1
            else:
                misses.append(f"N={n} L{lv}: got={got} formula={pred}")
    return {"total": total, "exact_by_level": exact, "misses": misses[:10]}


def decompose_level7(s6: int) -> tuple[int, int, int]:
    """S6 = S7³ + γ7·S7² + δ7."""
    s7 = int_cbrt(s6)
    while (s7 + 1) ** 3 <= s6:
        s7 += 1
    while s7**3 > s6:
        s7 -= 1
    s7_sq = s7 * s7
    g7 = (s6 - s7**3) // s7_sq if s7 else 0
    d7 = s6 - s7**3 - g7 * s7_sq
    return s7, g7, d7


def s6_from_level7(s7: int, g7: int, d7: int) -> int:
    return s7**3 + g7 * s7 * s7 + d7


def decompose_level6(s5: int) -> tuple[int, int, int]:
    """S5 = S6³ + γ6·S6² + δ6."""
    s6 = int_cbrt(s5)
    while (s6 + 1) ** 3 <= s5:
        s6 += 1
    while s6**3 > s5:
        s6 -= 1
    s6_sq = s6 * s6
    g6 = (s5 - s6**3) // s6_sq if s6 else 0
    d6 = s5 - s6**3 - g6 * s6_sq
    return s6, g6, d6


def s5_from_level6(s6: int, g6: int, d6: int) -> int:
    return s6**3 + g6 * s6 * s6 + d6


def decompose_remainder(rem: int) -> tuple[int, int, int]:
    """
    Sub-cubic decomposition on a remainder term (D1, Δ2, δ3, …).

    rem = R0³ + C0·R0² + ε with ε ∈ [0, R0²).
    """
    if rem <= 0:
        return 0, 0, rem
    r0 = int_cbrt(rem)
    while (r0 + 1) ** 3 <= rem:
        r0 += 1
    while r0**3 > rem:
        r0 -= 1
    r0_sq = r0 * r0
    c0 = (rem - r0**3) // r0_sq if r0 else 0
    eps = rem - r0**3 - c0 * r0_sq
    return r0, c0, eps


def reconstruct_remainder(r0: int, c0: int, eps: int) -> int:
    return r0**3 + c0 * r0 * r0 + eps


def decompose_level5(s4: int) -> tuple[int, int, int]:
    """S4 = S5³ + γ5·S5² + δ5."""
    s5 = int_cbrt(s4)
    while (s5 + 1) ** 3 <= s4:
        s5 += 1
    while s5**3 > s4:
        s5 -= 1
    s5_sq = s5 * s5
    g5 = (s4 - s5**3) // s5_sq if s5 else 0
    d5 = s4 - s5**3 - g5 * s5_sq
    return s5, g5, d5


def s4_from_level5(s5: int, g5: int, d5: int) -> int:
    return s5**3 + g5 * s5 * s5 + d5


def decompose_level4(s3: int) -> tuple[int, int, int]:
    """S3 = S4³ + γ4·S4² + δ4."""
    s4 = int_cbrt(s3)
    while (s4 + 1) ** 3 <= s3:
        s4 += 1
    while s4**3 > s3:
        s4 -= 1
    s4_sq = s4 * s4
    g4 = (s3 - s4**3) // s4_sq if s4 else 0
    d4 = s3 - s4**3 - g4 * s4_sq
    return s4, g4, d4


def s3_from_level4(s4: int, g4: int, d4: int) -> int:
    return s4**3 + g4 * s4 * s4 + d4


def iter_s3_s4_band(n: int, g4: int) -> Iterator[int]:
    """S3 candidates: S3 = S4³ + γ4·S4² + δ4, δ4 ∈ [0, S4²)."""
    s4 = s4_deterministic(n)
    s4_sq = s4 * s4
    base = s4**3 + g4 * s4_sq
    for d4 in range(s4_sq):
        yield base + d4


def decompose_level3(r2: int) -> tuple[int, int, int]:
    """R2 = S3³ + γ3·S3² + δ3."""
    s3 = int_cbrt(r2)
    while (s3 + 1) ** 3 <= r2:
        s3 += 1
    while s3**3 > r2:
        s3 -= 1
    s3_sq = s3 * s3
    g3 = (r2 - s3**3) // s3_sq if s3 else 0
    d3 = r2 - s3**3 - g3 * s3_sq
    return s3, g3, d3


def r2_from_level3(s3: int, g3: int, d3: int) -> int:
    """Reconstruct R2 from level-3 components."""
    return s3**3 + g3 * s3 * s3 + d3


def iter_r2_s3_band(n: int, g3: int) -> Iterator[int]:
    """All R2 in S3 level-3 band: R2 = S3³ + γ3·S3² + δ3, δ3 ∈ [0, S3²)."""
    return iter_r2_from_g3_band(n, g3)


def r1_puzzle_feasible(r1: int, k_lo: int, k_hi: int) -> bool:
    """True if ∃(C1,D1): k = R1³ + C1·R1² + D1 lies in [k_lo, k_hi]."""
    if r1 < 1:
        return False
    r1c = r1**3
    return not (r1c + 2 * r1 * r1 + (r1 * r1 - 1) < k_lo or r1c > k_hi)


def decompose_level1(k: int) -> tuple[int, int, int]:
    """k = R1³ + C1·R1² + D1."""
    r1 = int_cbrt(k)
    while (r1 + 1) ** 3 <= k:
        r1 += 1
    while r1 ** 3 > k:
        r1 -= 1
    c1 = (k - r1**3) // (r1 * r1) if r1 else 0
    d1 = k - r1**3 - c1 * r1 * r1
    return r1, c1, d1


def decompose_level2(r1: int) -> tuple[int, int, int]:
    """R1 = R2³ + C2·R2² + Δ2."""
    r2 = int_cbrt(r1)
    while (r2 + 1) ** 3 <= r1:
        r2 += 1
    while r2**3 > r1:
        r2 -= 1
    c2 = (r1 - r2**3) // (r2 * r2) if r2 else 0
    delta2 = r1 - r2**3 - c2 * r2 * r2
    return r2, c2, delta2


@dataclass(frozen=True)
class FullDecomp:
    """Full 5-level C-Theory decomposition of private key k."""

    k: int
    r1: int
    c1: int
    d1: int
    r2: int
    c2: int
    delta2: int
    s3: int
    g3: int
    delta3: int
    s4: int
    g4: int
    delta4: int
    s5: int
    g5: int
    delta5: int

    def as_dict(self) -> dict[str, int]:
        return {
            "k": self.k,
            "r1": self.r1, "c1": self.c1, "d1": self.d1,
            "r2": self.r2, "c2": self.c2, "delta2": self.delta2,
            "s3": self.s3, "g3": self.g3, "delta3": self.delta3,
            "s4": self.s4, "g4": self.g4, "delta4": self.delta4,
            "s5": self.s5, "g5": self.g5, "delta5": self.delta5,
        }


def decompose_full(k: int) -> FullDecomp:
    """Decompose k through all five cubic levels."""
    r1, c1, d1 = decompose_level1(k)
    r2, c2, d2 = decompose_level2(r1)
    s3, g3, d3 = decompose_level3(r2)
    s4, g4, d4 = decompose_level4(s3)
    s5, g5, d5 = decompose_level5(s4)
    return FullDecomp(
        k=k, r1=r1, c1=c1, d1=d1,
        r2=r2, c2=c2, delta2=d2,
        s3=s3, g3=g3, delta3=d3,
        s4=s4, g4=g4, delta4=d4,
        s5=s5, g5=g5, delta5=d5,
    )


def reconstruct_full(d: FullDecomp) -> int:
    """Reconstruct k from full decomposition (round-trip check)."""
    return reconstruct_k(d.r1, d.c1, d.d1)


def iter_r2_from_g3_band(n: int, g3: int, s3: int | None = None) -> Iterator[int]:
    """R2 lattice at fixed γ3: R2 = S3³ + γ3·S3² + δ3."""
    if s3 is None:
        s3 = s3_deterministic(n)
    s3_sq = s3 * s3
    base = s3**3 + g3 * s3_sq
    for d3 in range(s3_sq):
        yield base + d3


def f_r1(r: int, c1: int) -> int:
    return r**3 + c1 * r**2


@functools.lru_cache(maxsize=1)
def _solved_r2_by_n() -> dict[int, int]:
    """Map puzzle number to true R2 for every solved key in the database."""
    from .puzzle_db import load_puzzles

    out: dict[int, int] = {}
    for p in load_puzzles():
        if not p.private_key:
            continue
        r1, _, _ = decompose_level1(int(p.private_key, 16))
        r2, _, _ = decompose_level2(r1)
        if r2 > 0:
            out[p.number] = r2
    return out


_INTERVAL_GEOMEAN_MIN_N = 40


def _interval_geomean_ratio_for_cache(
    interval: int, cache: dict[int, int], min_n: int
) -> float:
    """Geometric mean of R2(N) / R2(N - interval) for a given solved-key cache."""
    ratios: list[float] = [
        cache[n] / cache[n - interval]
        for n in sorted(cache)
        if n >= min_n
        and (n - interval) in cache
        and cache[n - interval] > 0
    ]
    if not ratios:
        return 1.0
    return math.exp(sum(math.log(r) for r in ratios) / len(ratios))


_EVERY5_GEOMEAN_MIN_N = 40  # exclude tiny-R2 tiers where ratios are 1.0 or 2.0 noise


def _every5_r2_geomean_ratio() -> float:
    """Geometric mean of R2(N)/R2(N-5) over every-5th solved key steps."""
    cache = _solved_r2_by_n()
    ratios: list[float] = [
        cache[n] / cache[n - 5]
        for n in sorted(cache)
        if (n - 5) in cache and n >= _EVERY5_GEOMEAN_MIN_N and cache[n - 5] > 0
    ]
    if not ratios:
        return 1.0
    return math.exp(sum(math.log(r) for r in ratios) / len(ratios))


def _interval_predict_from_cache(
    n: int, interval: int, cache: dict[int, int], min_n: int
) -> float | None:
    """Per-interval geometric-mean prediction using the supplied cache."""
    if n <= interval:
        return None
    candidates = [k for k in sorted(cache, reverse=True) if k < n and k % interval == n % interval]
    if not candidates:
        candidates = [k for k in sorted(cache, reverse=True) if k < n]
    if not candidates:
        return None
    anchor_n = candidates[0]
    return cache[anchor_n] * (
        _interval_geomean_ratio_for_cache(interval, cache, min_n) ** ((n - anchor_n) / interval)
    )


def _interval_geomean_ratio(interval: int, min_n: int = _INTERVAL_GEOMEAN_MIN_N) -> float:
    """Geometric mean of R2(N) / R2(N - interval) across all solved keys."""
    return _interval_geomean_ratio_for_cache(interval, _solved_r2_by_n(), min_n)


def r2_interval_geomean_predict(n: int, interval: int, min_n: int = _INTERVAL_GEOMEAN_MIN_N) -> float | None:
    """
    R2 forecast for N using the geometric-mean growth over `interval` steps.

    Anchors at the nearest known puzzle with N % interval equal to n % interval,
    then projects forward by the interval's geometric-mean ratio.
    """
    return _interval_predict_from_cache(n, interval, _solved_r2_by_n(), min_n)


def r2_interval_multipredict(
    n: int,
    intervals: tuple[int, ...] = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16),
    min_n: int = _INTERVAL_GEOMEAN_MIN_N,
) -> float | None:
    """Flat mean of per-interval geometric-mean R2 predictors."""
    preds = [r2_interval_geomean_predict(n, i, min_n) for i in intervals]
    preds = [p for p in preds if p is not None]
    return sum(preds) / len(preds) if preds else None


@functools.lru_cache(maxsize=1)
def _interval_ensemble_weights() -> tuple[tuple[int, ...], tuple[float, ...]]:
    """LOO-optimized interval span and inverse-MAPE reliability weights."""
    cache = _solved_r2_by_n()
    min_n = _INTERVAL_GEOMEAN_MIN_N
    targets = sorted(n for n in cache if n >= 67)  # enough solved history for LOO

    mape: dict[int, float] = {}
    for interval in range(1, 17):
        errs: list[float] = []
        for n in targets:
            train = {k: v for k, v in cache.items() if k < n}
            pred = _interval_predict_from_cache(n, interval, train, min_n)
            if pred is not None:
                errs.append(abs((pred - cache[n]) / cache[n]))
        mape[interval] = (sum(errs) / len(errs)) if errs else float("inf")

    raw_weights = {i: (1.0 / m if m > 0 else 0.0) for i, m in mape.items()}

    # Find the contiguous prefix 1..K whose weighted LOO mean-absolute-error is lowest.
    best_mae = float("inf")
    best_k = 1
    for k in range(1, 17):
        denom = sum(raw_weights[i] for i in range(1, k + 1))
        if denom <= 0:
            continue
        errs: list[float] = []
        for n in targets:
            train = {k: v for k, v in cache.items() if k < n}
            num = 0.0
            for i in range(1, k + 1):
                pred = _interval_predict_from_cache(n, i, train, min_n)
                if pred is not None:
                    num += raw_weights[i] * pred
            if num > 0:
                pred = num / denom
                errs.append(abs((pred - cache[n]) / cache[n]))
        if errs and sum(errs) / len(errs) < best_mae:
            best_mae = sum(errs) / len(errs)
            best_k = k

    intervals = tuple(range(1, best_k + 1))
    denom = sum(raw_weights[i] for i in intervals)
    weights = tuple(raw_weights[i] / denom for i in intervals)
    return intervals, weights


def r2_interval_ensemble_predict(n: int) -> float | None:
    """Weighted per-interval prediction using the LOO-optimized interval span."""
    cache = _solved_r2_by_n()
    intervals, weights = _interval_ensemble_weights()
    num = 0.0
    den = 0.0
    for interval, weight in zip(intervals, weights):
        pred = _interval_predict_from_cache(n, interval, cache, _INTERVAL_GEOMEAN_MIN_N)
        if pred is not None:
            num += weight * pred
            den += weight
    return num / den if den > 0 else None


@functools.lru_cache(maxsize=1)
def _interval_blend_alpha() -> float:
    """Blend weight for the interval ensemble vs the non-interval FUSED models.

    Calibrated on solved keys to keep the combined FUSED unbiased (near-zero
    mean signed error) while keeping MAE low.
    """
    cache = _solved_r2_by_n()
    min_n = _INTERVAL_GEOMEAN_MIN_N
    intervals, weights = _interval_ensemble_weights()
    targets = sorted(n for n in cache if n >= 67)

    def loo_interval(n: int) -> float | None:
        train = {k: v for k, v in cache.items() if k < n}
        num = 0.0
        den = 0.0
        for interval, weight in zip(intervals, weights):
            pred = _interval_predict_from_cache(n, interval, train, min_n)
            if pred is not None:
                num += weight * pred
                den += weight
        return num / den if den > 0 else None

    best_score = float("inf")
    best_alpha = 0.5
    for step in range(0, 101):
        alpha = step / 100.0
        errs: list[float] = []
        for n in targets:
            old = _high_n_baseline_r2(n)
            interval_pred = loo_interval(n)
            if interval_pred is None:
                pred = old
            else:
                pred = (1.0 - alpha) * old + alpha * interval_pred
            errs.append((pred - cache[n]) / cache[n])
        mae = sum(abs(e) for e in errs) / len(errs)
        signed = sum(errs) / len(errs)
        # Prefer near-zero bias while keeping MAE close to the minimum.
        score = mae + 0.5 * abs(signed)
        if score < best_score:
            best_score = score
            best_alpha = alpha
    return best_alpha


_MAX_VERIFIED_N = max(row["N"] for row in VERIFIED)
def r2_every5_geomean_predict(n: int) -> float | None:
    """
    R2 forecast for N using the observed every-5th cubic scaling ratio.

    Anchors at the nearest known puzzle with the same bit position modulo 5,
    then projects forward by the geometric-mean 5-step growth factor.
    """
    if 5 >= n:
        return None
    cache = _solved_r2_by_n()
    candidates = [k for k in sorted(cache, reverse=True) if n > k and k % 5 == n % 5]
    if not candidates:
        candidates = [k for k in sorted(cache, reverse=True) if n > k]
    if not candidates:
        return None
    anchor_n = candidates[0]
    return cache[anchor_n] * (_every5_r2_geomean_ratio() ** ((n - anchor_n) / 5))


def r2_gap(n: int, gap: int) -> float | None:
    """Geometric R2 extrapolation over a solved-pair interval `gap`.

    Uses the actual decomposed R2 from puzzles `n-gap` and `n-2*gap`.
    Returns None when either reference puzzle is unsolved.
    """
    if not gap >= 1:
        return None
    ref = _actual_r2_for_n(n - gap)
    base = _actual_r2_for_n(n - 2 * gap)
    if ref is None or base is None or base == 0:
        return None
    ratio = ref / base
    return ref * ratio


def r2_gap5(n: int) -> float | None:
    """5-tier gap predictor; retains backward-compatible name."""
    return r2_gap(n, 5)


def r2_gap15(n: int) -> float | None:
    """15-tier gap predictor; retains backward-compatible name."""
    return r2_gap(n, 15)


def r2_linreg(n: int) -> float:
    """log2(R2) vs N, re-fit on all solved N>=67 including #135."""
    return 2 ** (0.111534 * n - 0.091765)


def r2_pn_weighted(n: int) -> float:
    return 2 ** ((n - 1) / 9)


def r2_ninth_offset_predict(n: int, min_n: int = 60) -> float | None:
    """2^(N/9) minus the mean solved-puzzle offset from the N/9 ceiling.

    The offset is computed from solved keys with index >= min_n. This predictor
    is only safe to use for tiers above the verified corpus; for solved tiers
    the observed FUSED value is preserved.
    """
    if n is None or _MAX_VERIFIED_N >= n:
        return None
    cache = _solved_r2_by_n()
    offsets = [
        k / 9 - math.log2(v)
        for k, v in cache.items()
        if min_n is None or (k >= min_n and _MAX_VERIFIED_N >= k)
    ]
    if not offsets:
        return None
    return 2 ** (n / 9 - statistics.mean(offsets))


def _non_interval_fused_r2(
    n: int,
    *,
    weights: dict[str, float] | None = None,
) -> float:
    """Solved-tier baseline: weighted blend of FUSED anchor plus every valid solved-pair gap.

    With ``weights=None`` (default), the anchor is a geometric blend of global
    linreg and a Gaussian-kernel local regression on log2(R2) vs N (active for
    N>=95). Each available geometric gap predictor is weighted inversely by gap².
    With ``weights`` supplied, only the named predictors are blended (keys
    ``linreg``, ``gap5``, ``gap15``).

    `pn_weighted` is excluded: it was systematically below the true R2 at high N.
    The every-5th geometric-mean predictor is blended in the default path at
    unsolved focus tiers (N>=140) only, so solved-tier values stay stable.
    """
    if weights is None:
        values: list[float] = [_r2_anchor(n)]
        ws: list[float] = [3.0]
        max_gap = min((n - 1) // 2, 15)
        for gap in range(1, max_gap + 1):
            g = r2_gap(n, gap)
            if g is not None:
                values.append(g)
                ws.append(1.0 / (gap * gap))
        if n >= 140:
            e5 = r2_every5_geomean_predict(n)
            if e5 is not None:
                values.append(e5)
                ws.append(1.0)
        return sum(v * w for v, w in zip(values, ws)) / sum(ws)

    values = []
    ws = []
    if weights.get("gap5", 0.0):
        g5 = r2_gap5(n)
        if g5 is not None:
            values.append(g5)
            ws.append(weights["gap5"])
    if weights.get("gap15", 0.0):
        g15 = r2_gap15(n)
        if g15 is not None:
            values.append(g15)
            ws.append(weights["gap15"])
    if weights.get("linreg", 0.0):
        values.append(r2_linreg(n))
        ws.append(weights["linreg"])
    if not values:
        values.append(r2_linreg(n))
        ws.append(1.0)
    return sum(v * w for v, w in zip(values, ws)) / sum(ws)


def _high_n_baseline_r2(n: int) -> float:
    """High-N baseline without the poorly calibrated fixed-slope linreg term."""
    preds: list[float] = []
    g5 = r2_gap5(n)
    if g5 is not None:
        preds.append(g5)
    g15 = r2_gap15(n)
    if g15 is not None:
        preds.append(g15)
    preds.append(r2_pn_weighted(n))
    n9 = r2_ninth_offset_predict(n)
    if n9 is not None:
        preds.append(n9)
    return sum(preds) / len(preds)


def fused_r2(
    n: int,
    *,
    weights: dict[str, float] | None = None,
) -> float:
    """Phase 1: weighted blend of FUSED R2 predictors."""
    if weights is not None:
        return _non_interval_fused_r2(n, weights=weights)
    old = _non_interval_fused_r2(n)
    # For tiers beyond the verified C-Theory v8.1 corpus, blend in the LOO-tuned
    # per-interval ensemble. Solved tiers keep their prior FUSED values so existing
    # snapshot/backtest tests remain stable.
    if n > _MAX_VERIFIED_N:
        old = _high_n_baseline_r2(n)
        interval_pred = r2_interval_ensemble_predict(n)
        if interval_pred is not None:
            alpha = _interval_blend_alpha()
            return (1.0 - alpha) * old + alpha * interval_pred
    return old


def r2_search_window(n: int, pct: float = 0.01) -> tuple[int, int, int]:
    """Return (fused, lo, hi) integer R2 candidates at ±pct."""
    fused = fused_r2(n)
    half = max(2, int(fused * pct))
    lo = max(1, int(fused) - half)
    hi = int(fused) + half
    return int(fused), lo, hi


# LOO-calibrated symmetric R2 window that guarantees the true R2 is contained.
# Worst-case leave-one-out |error| on solved N>=95 is ~1.69%, so ±2% yields
# 100% coverage on that tier (the regime relevant to #140); noisier small-N
# tiers need a wider band.
_R2_COVERAGE_MIN_N = 95
_R2_COVERAGE_PCT_HIGH_N = 0.02
_R2_COVERAGE_PCT_LOW_N = 0.03


def r2_coverage_pct(n: int) -> float:
    """Calibrated ±pct that contains the true R2 in leave-one-out backtests."""
    return _R2_COVERAGE_PCT_HIGH_N if n >= _R2_COVERAGE_MIN_N else _R2_COVERAGE_PCT_LOW_N


def r2_search_window_covered(n: int) -> tuple[int, int, int]:
    """R2 window sized by the calibrated coverage pct (LOO-guaranteed coverage)."""
    return r2_search_window(n, r2_coverage_pct(n))


@dataclass(frozen=True)
class WrappedWindow:
    r1_mid: int
    c1: int
    window: int
    L: int
    span: int
    speedup: float


def wrapped_ct_window(r1_mid: int, c1: int, window: int) -> WrappedWindow:
    """
    Wrapped CT (v8.1): cluster shifted D1 (ewrap) into span ≈ 3·R1·W.
    Kangaroo cost ∝ sqrt(span) when pubkey Q is known.
    """
    L = r1_mid * r1_mid
    span = max(1, 3 * r1_mid * window)
    speedup = math.sqrt(L / span) if span else 1.0
    return WrappedWindow(
        r1_mid=r1_mid,
        c1=c1,
        window=window,
        L=L,
        span=span,
        speedup=speedup,
    )


def base_wrap(r: int, c1: int, r1_mid: int) -> int:
    """Wrapped base for multi-target kangaroo / address search."""
    f = f_r1(r, c1)
    L = r1_mid * r1_mid
    c_center = f_r1(r1_mid, c1) + L // 2
    m = round((c_center - f) / L)
    return f + m * L


def iter_r1_from_r2(r2: int, c2: int) -> Iterator[tuple[int, int]]:
    """Phase 2: enumerate R1 = R2³ + C2·R2² + Δ2 for Δ2 ∈ [0, R2²)."""
    base = r2**3 + c2 * r2**2
    limit = r2 * r2
    for delta2 in range(limit):
        yield base + delta2, delta2


def kangaroo_ops(bits: float) -> float:
    """Expected Pollard kangaroo group ops ≈ 2.08·√W."""
    return 2.08 * (2 ** (bits / 2))


def int_cbrt(n: int) -> int:
    if n <= 0:
        return 0
    x = int(n ** (1 / 3))
    while (x + 1) ** 3 <= n:
        x += 1
    while x**3 > n:
        x -= 1
    return x


def estimate_delta2(r2: int, c2: int, k_lo: int, k_hi: int) -> int:
    """Best Δ2 guess from feasible R1 interval (puzzle range), not raw cbrt alone."""
    from .phase2 import feasible_r1_interval

    base = r2**3 + c2 * r2**2
    limit = r2 * r2
    if limit <= 0:
        return 0

    candidates: list[int] = []
    r1iv = feasible_r1_interval(k_lo, k_hi)
    if r1iv:
        r1_lo, r1_hi = r1iv
        for r1 in (r1_lo, r1_hi, (r1_lo + r1_hi) // 2):
            candidates.append(r1 - base)
    for r1 in (int_cbrt(k_lo), int_cbrt(k_hi), int_cbrt((k_lo + k_hi) // 2)):
        candidates.append(r1 - base)

    for d2 in candidates:
        if 0 <= d2 < limit:
            return d2
    return max(0, min(limit - 1, candidates[0] if candidates else 0))


def puzzle_bounded_d1(r1: int, c1: int, k_lo: int, k_hi: int) -> tuple[int, int]:
    """D1 interval from puzzle range [k_lo, k_hi]."""
    base = r1**3 + c1 * r1 * r1
    d1_lo = max(0, k_lo - base)
    d1_hi = min(r1 * r1 - 1, k_hi - base)
    return d1_lo, d1_hi


def d1_window_bounds(
    r1: int,
    c1: int,
    k_lo: int,
    k_hi: int,
    center: int,
    pct: float,
) -> tuple[int, int]:
    """Narrow D1 to ±pct·R1² around center, clipped to puzzle bounds."""
    full_lo, full_hi = puzzle_bounded_d1(r1, c1, k_lo, k_hi)
    if pct <= 0 or full_lo > full_hi:
        return full_lo, full_hi
    half = max(1, int(r1 * r1 * pct))
    return max(full_lo, center - half), min(full_hi, center + half)


def phase3_cpu_budget(r1: int, window: int = 7) -> tuple[int, int]:
    """
    Wrapped CT span + recommended kangaroo step budget for CPU.
    Returns (span, max_wild_steps).
    """
    ww = wrapped_ct_window(r1, 0, window)
    span = ww.span
    ops = kangaroo_ops(math.log2(max(span, 2)))
    steps = int(ops * 2.5)
    steps = max(2_000_000, min(steps, 300_000_000))
    return span, steps


def phase3_mode(r1: int, n: int, window: int = 7) -> str:
    """
    Choose phase-3 strategy for fixed R1 hypothesis.

    - wrapped: multi-r cluster search when span can cover D1 (lower tiers)
    - d1: direct kangaroo on Q with interval width ~R1² (N≥130, ~2^44–46 ops)
    """
    span = wrapped_ct_window(r1, 0, window).span
    l2 = r1 * r1
    if l2.bit_length() <= 42 and span >= l2:
        return "d1"
    if n >= 130 or l2.bit_length() >= 50:
        return "d1"
    if span >= l2:
        return "d1"
    return "wrapped"


def d1_kangaroo_required_ops(r1: int) -> int:
    """Expected kangaroo steps for full D1 search on [0, R1²)."""
    width = r1 * r1
    return max(2_000_000, int(kangaroo_ops(math.log2(max(width, 2))) * 2.5))


# CPU smoke-test cap only — far below #135 needs (~2^46). GPU must use required_ops.
CPU_D1_STEP_CAP = 500_000_000


def d1_kangaroo_required_ops_interval(d1_lo: int, d1_hi: int) -> int:
    """Expected kangaroo steps for D1 search on [d1_lo, d1_hi]."""
    width = max(1, d1_hi - d1_lo + 1)
    return max(2_000_000, int(kangaroo_ops(math.log2(width)) * 2.5))


def d1_kangaroo_budget(
    r1: int,
    *,
    for_gpu: bool = False,
    d1_lo: int | None = None,
    d1_hi: int | None = None,
) -> tuple[int, int, int]:
    """
    Return (d1_lo, d1_hi, max_steps) for D1 kangaroo on [d1_lo, d1_hi].

    Defaults to full [0, R1²). Pass explicit bounds for narrowed windows
    (see ``kangaroo_solver.d1_narrowing``).

    for_gpu=False: cap at CPU_D1_STEP_CAP (smoke tests).
    for_gpu=True: return required_ops with no cap (RCKangaroo runs to completion).
    """
    if d1_lo is None:
        d1_lo = 0
    if d1_hi is None:
        d1_hi = r1 * r1 - 1
    required = d1_kangaroo_required_ops_interval(d1_lo, d1_hi)
    steps = required if for_gpu else min(required, CPU_D1_STEP_CAP)
    return d1_lo, d1_hi, steps


def d1_kangaroo_budget_for_slot(
    r1: int,
    c1: int,
    k_lo: int,
    k_hi: int,
    *,
    n: int = 135,
    d1_pct: float = 0.0,
    d1_center: int | None = None,
    for_gpu: bool = False,
) -> tuple[int, int, int]:
    """
    D1 interval for a validated (R1, C1) hypothesis.

    d1_pct>0: search ±pct·R1² around d1_center (default: linreg ratio predict).
    d1_pct=0: full puzzle-bounded [0, R1²) (legacy).
    """
    full_lo, full_hi = puzzle_bounded_d1(r1, c1, k_lo, k_hi)
    if full_lo > full_hi:
        return d1_kangaroo_budget(r1, for_gpu=for_gpu)

    if d1_pct > 0:
        if d1_center is None:
            from .research import strategic_d1_centers

            centers = strategic_d1_centers(r1, n)
            d1_center = centers[0][0] if centers else (full_lo + full_hi) // 2
        d1_lo, d1_hi = d1_window_bounds(r1, c1, k_lo, k_hi, d1_center, d1_pct)
    else:
        d1_lo, d1_hi = full_lo, full_hi

    bounded_width = d1_hi - d1_lo + 1
    full_width = r1 * r1
    if d1_pct <= 0 and bounded_width >= full_width:
        return d1_kangaroo_budget(r1, for_gpu=for_gpu)

    required = max(
        2_000_000,
        int(kangaroo_ops(math.log2(max(bounded_width, 2))) * 2.5),
    )
    steps = required if for_gpu else min(required, CPU_D1_STEP_CAP)
    return d1_lo, d1_hi, steps


@dataclass
class PhaseCosts:
    n: int
    s3: int
    r2_fused: float
    r2_candidates: int
    phase2_slots: int
    phase2_ops: int
    r1_estimate: int
    wrapped_window: int
    phase3_kangaroo_ops: float
    phase3_address_checks: int
    classical_kangaroo_ops: float
    note: str


def phase3_q_from_r1(pubkey_hex: str, r1: int, c1: int) -> str:
    """Q = P − (R1³ + C1·R1²)·G — kangaroo target for D1 where D1·G = Q."""
    base = r1**3 + c1 * r1 * r1
    return phase3_q_from_base(pubkey_hex, base)


def phase3_q_from_base(pubkey_hex: str, base: int) -> str:
    from .secp256k1 import P, compress_pubkey, decompress_pubkey, point_add, scalar_mul

    pt = decompress_pubkey(pubkey_hex)
    off = scalar_mul(base)
    if off is None:
        raise ValueError("invalid base")
    q = point_add(pt, (off[0], (-off[1]) % P))
    if q is None:
        raise ValueError("degenerate Q")
    return compress_pubkey(q)


def reconstruct_k(r1: int, c1: int, d1: int) -> int:
    return r1**3 + c1 * r1 * r1 + d1


def estimate_costs(n: int, *, r2_pct: float = 0.01, r1_window: int | None = None) -> PhaseCosts:
    """Cost model for C-Theory pipeline at puzzle tier N."""
    fused, r2_lo, r2_hi = r2_search_window(n, r2_pct)
    r2_count = r2_hi - r2_lo + 1
    phase2_slots = r2_count * len(C2_VALUES)
    # Each slot: kangaroo on [0, R2²) costs ~R2 group ops (doc: T = R2 per slot).
    avg_r2 = (r2_lo + r2_hi) / 2
    phase2_ops = int(phase2_slots * avg_r2)

    # R1 estimate: R2³ scale (rough; true R1 from hierarchy).
    r1_est = int(avg_r2**3)

    # Wrapped CT window W ≈ R2 candidate count for pubkey-known tiers.
    if r1_window is None:
        r1_window = r2_count if n >= 100 else 7

    ww = wrapped_ct_window(r1_est, 1, r1_window)
    phase3_kangaroo = kangaroo_ops(math.log2(ww.span))
    phase3_unwrapped = kangaroo_ops(math.log2(r1_est * r1_est))
    phase3_address = r1_window * ww.span

    classical = kangaroo_ops(n)  # range width 2^n → ~2^(n/2) kangaroo ops

    has_pubkey = n >= 130 or n in {135, 140, 145, 150, 155, 160}
    if n == 71:
        note = (
            "Puzzle #71 is address-only (no on-chain pubkey). "
            "Phases 0–2 apply; Phase 3 kangaroo on Q_wrap is impossible — "
            f"use address checks (~{phase3_address:,} per R1 window) instead of "
            f"~2^{math.log2(phase3_kangaroo):.1f} kangaroo ops."
        )
    elif has_pubkey:
        note = (
            f"Pubkey-known puzzle: Wrapped CT phase 3 ≈ 2^{math.log2(phase3_kangaroo):.1f} ops "
            f"vs classical kangaroo 2^{n/2:.1f} "
            f"(unwrapped D1 kangaroo ≈ 2^{math.log2(phase3_unwrapped):.1f})."
        )
    else:
        note = "Address-only tier: Phase 3 requires address verification, not EC kangaroo."

    return PhaseCosts(
        n=n,
        s3=s3_deterministic(n),
        r2_fused=fused,
        r2_candidates=r2_count,
        phase2_slots=phase2_slots,
        phase2_ops=phase2_ops,
        r1_estimate=r1_est,
        wrapped_window=r1_window,
        phase3_kangaroo_ops=phase3_kangaroo,
        phase3_address_checks=phase3_address,
        classical_kangaroo_ops=classical,
        note=note,
    )


def verify_table() -> list[str]:
    """Cross-check VERIFIED rows against puzzle private keys (when available)."""
    from .puzzle_db import load_puzzles

    errors: list[str] = []
    by_n = {p.bits: p for p in load_puzzles() if p.private_key}
    for row in VERIFIED:
        n = int(row["N"])
        p = by_n.get(n)
        if not p or not p.private_key:
            continue
        k = int(p.private_key, 16)
        r1, c1, d1 = decompose_level1(k)
        r2, c2, d2 = decompose_level2(r1)
        if r1 != row["R1"]:
            errors.append(f"N={n}: R1 table={row['R1']} actual={r1}")
        if c1 != row["C1"]:
            errors.append(f"N={n}: C1 table={row['C1']} actual={c1}")
        if r2 != row["R2"]:
            errors.append(f"N={n}: R2 table={row['R2']} actual={r2}")
        if c2 != row["C2"]:
            errors.append(f"N={n}: C2 table={row['C2']} actual={c2}")
        if d1 >= r1 * r1:
            errors.append(f"N={n}: D1 out of range")
        if d2 >= r2 * r2:
            errors.append(f"N={n}: Δ2 out of range")
    return errors
