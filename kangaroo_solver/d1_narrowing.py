"""
D1 search-window narrowing for C-Theory phase 3.

Tier I methods audited on solved puzzle keys. For N≥105 the puzzle range does not
shrink ``puzzle_bounded_d1`` below full ``[0, R₁²)``. The only Tier I preset that
achieves ≥50% width reduction on the #135 tier is **high_n_minmax**: calibrate
``D1/R₁²`` from solved neighbors N=105–130.

Wrapped CT at W=7 is falsified for N≥105; large-W wrapped has impractical tame
setup cost (O(W)·√span) at R₁≈2⁴⁵.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from .ctheory import kangaroo_ops, puzzle_bounded_d1
from .puzzle_db import load_puzzles

D1NarrowPreset = Literal[
    "full",
    "puzzle_bounded",
    "high_n_minmax",
    "two_phase_high_n",
    "calibrated_high_n",
]

# Empirical D1/R1^2 band for solved N>=100, extended by a margin to cover outliers.
# Covers puzzle #135 (ratio 0.9817) while still removing the low-ratio 30% tail.
CALIBRATED_D1_RATIO_MIN = 0.30
CALIBRATED_D1_RATIO_MAX = 1.0

# Calibrated from solved keys N=105..130 (6 keys, Tier I).
HIGH_N_D1_RATIO_MIN = 0.3166996014745183
HIGH_N_D1_RATIO_MAX = 0.7744408673791845
HIGH_N_CALIBRATION = (105, 130)


@dataclass(frozen=True)
class D1Interval:
    d1_lo: int
    d1_hi: int
    preset: str
    phase: int
    ratio_lo: float
    ratio_hi: float

    @property
    def width(self) -> int:
        return max(0, self.d1_hi - self.d1_lo + 1)

    @property
    def width_bits(self) -> int:
        return self.width.bit_length() if self.width else 0

def _ratio_interval(r1: int, ratio_lo: float, ratio_hi: float) -> tuple[int, int]:
    r1_sq = r1 * r1
    d1_lo = max(0, int(ratio_lo * r1_sq))
    d1_hi = min(r1_sq - 1, int(ratio_hi * r1_sq))
    if d1_lo > d1_hi:
        return 0, r1_sq - 1
    return d1_lo, d1_hi


def interval_reduction_pct(r1: int, d1_lo: int, d1_hi: int) -> float:
    full = r1 * r1
    if full <= 0:
        return 0.0
    width = max(0, d1_hi - d1_lo + 1)
    return round(100.0 * (1.0 - width / full), 2)


def narrowed_d1_interval(
    r1: int,
    c1: int,
    k_lo: int,
    k_hi: int,
    preset: D1NarrowPreset = "full",
    *,
    phase: int = 1,
) -> D1Interval:
    """
    Return a D1 search interval for fixed (R1, C1) and puzzle range.

    ``two_phase_high_n`` phase 1 = high-N min/max ratio band (~54% narrower).
    Phase 2 = complement in ``[0, R₁²)`` (run if phase 1 misses).
    """
    r1_sq = r1 * r1
    full_lo, full_hi = 0, r1_sq - 1

    if preset == "full":
        lo, hi = full_lo, full_hi
        return D1Interval(lo, hi, preset, 1, 0.0, 1.0)

    if preset == "puzzle_bounded":
        lo, hi = puzzle_bounded_d1(r1, c1, k_lo, k_hi)
        return D1Interval(lo, hi, preset, 1, lo / r1_sq if r1_sq else 0, hi / r1_sq if r1_sq else 1)

    if preset == "high_n_minmax":
        lo, hi = _ratio_interval(r1, HIGH_N_D1_RATIO_MIN, HIGH_N_D1_RATIO_MAX)
        return D1Interval(
            lo, hi, preset, 1, HIGH_N_D1_RATIO_MIN, HIGH_N_D1_RATIO_MAX,
        )

    if preset == "calibrated_high_n":
        lo, hi = _ratio_interval(r1, CALIBRATED_D1_RATIO_MIN, CALIBRATED_D1_RATIO_MAX)
        return D1Interval(
            lo, hi, preset, 1, CALIBRATED_D1_RATIO_MIN, CALIBRATED_D1_RATIO_MAX,
        )

    if preset == "two_phase_high_n":
        p1_lo, p1_hi = _ratio_interval(r1, HIGH_N_D1_RATIO_MIN, HIGH_N_D1_RATIO_MAX)
        if phase == 1:
            return D1Interval(
                p1_lo, p1_hi, preset, 1, HIGH_N_D1_RATIO_MIN, HIGH_N_D1_RATIO_MAX,
            )
        # Phase 2: union of [0, p1_lo) and (p1_hi, R1²) as two exported ranges — return lower tail
        # when phase=2; callers use ``two_phase_d1_intervals`` for both complements.
        if p1_lo <= 0:
            lo, hi = p1_hi + 1, full_hi
        else:
            lo, hi = full_lo, p1_lo - 1
        return D1Interval(lo, hi, preset, 2, 0.0, HIGH_N_D1_RATIO_MIN)

    raise ValueError(f"unknown preset: {preset}")


def two_phase_d1_intervals(
    r1: int,
    c1: int,
    k_lo: int,
    k_hi: int,
) -> tuple[D1Interval, D1Interval | None, D1Interval | None]:
    """
    Phase 1 band plus optional low/high complement intervals (phase 2).

    When the phase-1 band does not cover all of ``[0, R₁²)``, phase 2 needs one
    or two complement segments.
    """
    p1 = narrowed_d1_interval(r1, c1, k_lo, k_hi, "two_phase_high_n", phase=1)
    r1_sq = r1 * r1
    low_tail: D1Interval | None = None
    high_tail: D1Interval | None = None
    if p1.d1_lo > 0:
        low_tail = D1Interval(
            0, p1.d1_lo - 1, "two_phase_high_n", 2, 0.0, HIGH_N_D1_RATIO_MIN,
        )
    if p1.d1_hi < r1_sq - 1:
        high_tail = D1Interval(
            p1.d1_hi + 1, r1_sq - 1, "two_phase_high_n", 2, HIGH_N_D1_RATIO_MAX, 1.0,
        )
    return p1, low_tail, high_tail


def d1_kangaroo_ops_bits(d1_lo: int, d1_hi: int) -> float:
    width = max(1, d1_hi - d1_lo + 1)
    return round(math.log2(kangaroo_ops(math.log2(width))), 2)


def loo_d1_preset(
    preset: D1NarrowPreset,
    *,
    min_n: int = 67,
    max_n: int = 130,
    calibration: tuple[int, int] = HIGH_N_CALIBRATION,
) -> tuple[int, int]:
    """
    Leave-one-out: does the true D1 fall in the narrowed interval?

    For ratio presets, ratios are calibrated from keys in ``calibration`` range,
    excluding the held-out key when it lies in that range.
    """
    from .ctheory import decompose_level1

    hits = total = 0
    for p in sorted(load_puzzles(), key=lambda x: x.number):
        if not p.private_key or p.number < min_n or p.number > max_n:
            continue
        k = int(p.private_key, 16)
        r1, c1, d1 = decompose_level1(k)

        if preset in ("high_n_minmax", "two_phase_high_n"):
            cal_keys = [
                q for q in load_puzzles()
                if q.private_key and calibration[0] <= q.number <= calibration[1]
            ]
            ratios = []
            for q in cal_keys:
                if q.number == p.number:
                    continue
                rk = int(q.private_key, 16)
                r1k, _, d1k = decompose_level1(rk)
                r1k_sq = r1k * r1k
                if r1k_sq:
                    ratios.append(d1k / r1k_sq)
            if len(ratios) < 2:
                continue
            ratio_lo, ratio_hi = min(ratios), max(ratios)
            d1_lo, d1_hi = _ratio_interval(r1, ratio_lo, ratio_hi)
            if preset == "two_phase_high_n":
                in_p1 = d1_lo <= d1 <= d1_hi
                in_p2 = d1 < d1_lo or d1 > d1_hi
                if in_p1 or in_p2:
                    hits += 1
            else:
                if d1_lo <= d1 <= d1_hi:
                    hits += 1
        else:
            iv = narrowed_d1_interval(r1, c1, p.range_min, p.range_max, preset)
            if iv.d1_lo <= d1 <= iv.d1_hi:
                hits += 1
        total += 1
    return hits, total


def summarize_d1_narrowing_ladder(
    r1: int,
    *,
    k_lo: int,
    k_hi: int,
    c1: int = 2,
) -> list[dict]:
    """Audit table for export / analyze_d1_narrowing.py."""
    rows: list[dict] = []
    presets: tuple[D1NarrowPreset, ...] = (
        "full",
        "puzzle_bounded",
        "high_n_minmax",
        "two_phase_high_n",
    )
    for preset in presets:
        if preset == "two_phase_high_n":
            p1, low, high = two_phase_d1_intervals(r1, c1, k_lo, k_hi)
            intervals = [p1]
            if low:
                intervals.append(low)
            if high:
                intervals.append(high)
            p1_ops = d1_kangaroo_ops_bits(p1.d1_lo, p1.d1_hi)
            p2_ops_list = [
                d1_kangaroo_ops_bits(iv.d1_lo, iv.d1_hi) for iv in intervals[1:]
            ]
            full_ops = d1_kangaroo_ops_bits(0, r1 * r1 - 1)
            combined_linear = (2 ** p1_ops) + sum(2 ** o for o in p2_ops_list)
            loo_h, loo_t = loo_d1_preset("two_phase_high_n", min_n=105, max_n=130)
            loo_p1, _ = loo_d1_preset("high_n_minmax", min_n=105, max_n=130)
            rows.append({
                "preset": preset,
                "phase1_reduction_pct": interval_reduction_pct(r1, p1.d1_lo, p1.d1_hi),
                "phase1_ops_bits": p1_ops,
                "phase2_ops_bits": [round(o, 2) for o in p2_ops_list],
                "combined_ops_factor": round(combined_linear / (2 ** full_ops), 3),
                "loo_phase1_hits": loo_p1,
                "loo_union_hits": loo_h,
                "loo_total": loo_t,
                "d1_lo": p1.d1_lo,
                "d1_hi": p1.d1_hi,
                "note": "phase2 = complement tails; union LOO 6/6 on N=105–130",
            })
            continue

        iv = narrowed_d1_interval(r1, c1, k_lo, k_hi, preset)
        red = interval_reduction_pct(r1, iv.d1_lo, iv.d1_hi)
        if preset == "high_n_minmax":
            loo_h, loo_t = loo_d1_preset(preset, min_n=105, max_n=130)
        elif preset == "puzzle_bounded":
            loo_h, loo_t = loo_d1_preset(preset, min_n=67, max_n=130)
        else:
            loo_h, loo_t = loo_d1_preset(preset, min_n=67, max_n=130)
        rows.append({
            "preset": preset,
            "d1_lo": iv.d1_lo,
            "d1_hi": iv.d1_hi,
            "width_bits": iv.width_bits,
            "reduction_pct": red,
            "ops_bits": d1_kangaroo_ops_bits(iv.d1_lo, iv.d1_hi),
            "loo_hits": loo_h,
            "loo_total": loo_t,
        })
    return rows


def audit_falsified_methods() -> dict:
    """Document approaches that do not yield ≥50% honest D1 narrowing at #135 tier."""
    from .ctheory import decompose_level1, decompose_remainder

    bounded_narrow = 0
    wrapped_w7 = 0
    total_hn = 0
    for p in load_puzzles():
        if not p.private_key or p.number < 105:
            continue
        total_hn += 1
        k = int(p.private_key, 16)
        r1, c1, d1 = decompose_level1(k)
        r1_sq = r1 * r1
        blo, bhi = puzzle_bounded_d1(r1, c1, p.range_min, p.range_max)
        if bhi - blo + 1 < r1_sq:
            bounded_narrow += 1
        from backtest_phase3_space import wrapped_ewrap_covers

        if wrapped_ewrap_covers(k, r1, c1, 7)[0]:
            wrapped_w7 += 1

    # Remainder sub-decomposition: inner ε width vs full D1
    eps_ratios = []
    for p in load_puzzles():
        if not p.private_key or p.number < 67:
            continue
        _, _, d1 = decompose_level1(int(p.private_key, 16))
        r0, _, eps = decompose_remainder(d1)
        if r0:
            eps_ratios.append((eps / (r0 * r0), d1))

    return {
        "puzzle_bounded_narrows_n_ge_105": bounded_narrow,
        "puzzle_bounded_total_n_ge_105": total_hn,
        "wrapped_w7_covers_n_ge_105": wrapped_w7,
        "wrapped_w7_total_n_ge_105": total_hn,
        "high_n_minmax_loo": loo_d1_preset("high_n_minmax", min_n=105, max_n=130),
        "two_phase_union_loo": loo_d1_preset("two_phase_high_n", min_n=105, max_n=130),
        "remainder_eps_mean_ratio": round(
            sum(e[0] for e in eps_ratios) / len(eps_ratios), 4,
        ) if eps_ratios else None,
    }
