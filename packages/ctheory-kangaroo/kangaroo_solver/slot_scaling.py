"""Post-slot D1 kangaroo cost scaling (oracle / backtest metrics)."""

from __future__ import annotations

import math
from dataclasses import dataclass

from .ctheory import d1_kangaroo_required_ops, decompose_full, kangaroo_ops, s3_deterministic

FLOOR_OPS = 2_000_000
FLOOR_OPS_BITS = math.log2(FLOOR_OPS)
KANGAROO_OPS_FACTOR = 2.08
COMPLETION_FACTOR = 2.5
ASYMPTOTIC_OFFSET = math.log2(KANGAROO_OPS_FACTOR) + math.log2(COMPLETION_FACTOR)


def actual_min_search_ops_bits(r1: int) -> float:
    """log₂(d1_kangaroo_required_ops(r1)) — includes 2.5× completion and 2M floor."""
    return math.log2(d1_kangaroo_required_ops(r1))


def asymptotic_min_bits(n: int) -> float:
    """max(FLOOR_OPS_BITS, n/3 + ASYMPTOTIC_OFFSET) without using measured r1."""
    return max(FLOOR_OPS_BITS, n / 3 + ASYMPTOTIC_OFFSET)


def asymptotic_min_bits_from_r1(n: int, r1: int) -> float:
    """Closed form using measured r1: max(floor, log2(r1) + offset)."""
    return max(FLOOR_OPS_BITS, math.log2(r1) + ASYMPTOTIC_OFFSET)


def is_on_ops_floor(r1: int) -> bool:
    return d1_kangaroo_required_ops(r1) == FLOOR_OPS


def kangaroo_ops_bits_only(r1: int) -> float:
    """log₂(kangaroo_ops(R1²)) — no completion factor or floor."""
    width = r1 * r1
    return math.log2(kangaroo_ops(math.log2(max(width, 2))))


@dataclass(frozen=True)
class ScalingRow:
    n: int
    r1: int
    log2_r1: float
    n_over_3: float
    actual_min_bits: float
    kangaroo_ops_bits: float
    asymptotic_estimate: float
    asymptotic_delta: float
    on_floor: bool

    @classmethod
    def from_key(cls, n: int, k: int) -> ScalingRow:
        d = decompose_full(k)
        actual = actual_min_search_ops_bits(d.r1)
        estimate = asymptotic_min_bits_from_r1(n, d.r1)
        return cls(
            n=n,
            r1=d.r1,
            log2_r1=round(math.log2(d.r1), 2),
            n_over_3=round(n / 3, 2),
            actual_min_bits=round(actual, 2),
            kangaroo_ops_bits=round(kangaroo_ops_bits_only(d.r1), 2),
            asymptotic_estimate=round(estimate, 2),
            asymptotic_delta=round(actual - estimate, 2),
            on_floor=is_on_ops_floor(d.r1),
        )


def check_floor_for_small_n(n: int, r1: int) -> bool:
    """n ≤ 56 keys must sit on the 2M-operation floor."""
    if n > 56:
        return True
    return is_on_ops_floor(r1) and math.isclose(
        actual_min_search_ops_bits(r1), FLOOR_OPS_BITS, rel_tol=0, abs_tol=1e-9
    )


def external_entry_from_key(n: int, k: int) -> dict:
    """Build an external-schema JSON entry from a private key integer."""
    d = decompose_full(k)
    req = d1_kangaroo_required_ops(d.r1)
    return {
        "n": n,
        "k_hex": format(k, "x"),
        "instant_oracle_slot": {
            "r1": d.r1,
            "c1": d.c1,
            "d1": d.d1,
            "r2": d.r2,
            "c2": d.c2,
            "gamma3": d.g3,
            "delta2": d.delta2,
        },
        "s3_formula": s3_deterministic(n),
        "min_search_ops_bits_if_slot_known": round(math.log2(req), 2),
    }
