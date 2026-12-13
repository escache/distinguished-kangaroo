"""Injectable CSP constraints for C-Theory hunt."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..ctheory import decompose_level3, fused_r2
from ..phase2 import feasible_delta2_interval
from ..research import SearchNarrowing

Assignment = dict[str, Any]
ConstraintFn = Callable[[Assignment], bool]


def gamma3_filter(narrowing: SearchNarrowing | None) -> ConstraintFn | None:
    if narrowing is None:
        return None

    def _check(a: Assignment) -> bool:
        r2 = a.get("r2")
        if r2 is None:
            return True
        _, g3, _ = decompose_level3(int(r2))
        if narrowing.gamma3_allow is not None and g3 not in narrowing.gamma3_allow:
            return False
        if narrowing.gamma3_exclude and g3 in narrowing.gamma3_exclude:
            return False
        return True

    return _check


def fused_window(n: int, narrowing: SearchNarrowing | None) -> ConstraintFn | None:
    if narrowing is None or narrowing.fused_pct is None:
        return None
    fused = fused_r2(n)
    pct = narrowing.fused_pct

    def _check(a: Assignment) -> bool:
        r2 = a.get("r2")
        if r2 is None:
            return True
        return abs(int(r2) - fused) / fused <= pct

    return _check


def delta2_feasible(n: int, k_lo: int, k_hi: int) -> ConstraintFn:
    def _check(a: Assignment) -> bool:
        r2, c2, d2 = a.get("r2"), a.get("c2"), a.get("delta2")
        if r2 is None or c2 is None:
            return True
        if d2 is None:
            return feasible_delta2_interval(int(r2), int(c2), k_lo, k_hi) is not None
        iv = feasible_delta2_interval(int(r2), int(c2), k_lo, k_hi)
        if iv is None:
            return False
        lo, hi = iv
        return lo <= int(d2) <= hi

    return _check


def r2_in_lattice(allowed: frozenset[int]) -> ConstraintFn:
    def _check(a: Assignment) -> bool:
        r2 = a.get("r2")
        if r2 is None:
            return True
        return int(r2) in allowed

    return _check


def gamma3_equals(g3: int) -> ConstraintFn:
    def _check(a: Assignment) -> bool:
        r2 = a.get("r2")
        if r2 is None:
            return True
        _, got, _ = decompose_level3(int(r2))
        return got == g3

    return _check


def build_default_constraints(
    n: int,
    k_lo: int,
    k_hi: int,
    *,
    narrowing: SearchNarrowing | None = None,
    r2_lattice: frozenset[int] | None = None,
) -> dict[str, ConstraintFn]:
    """Named constraints wired from hunt presets."""
    out: dict[str, ConstraintFn] = {
        "delta2_feasible": delta2_feasible(n, k_lo, k_hi),
    }
    if r2_lattice is not None:
        out["r2_feasible_lattice"] = r2_in_lattice(r2_lattice)
    gf = gamma3_filter(narrowing)
    if gf is not None:
        out["gamma3_filter"] = gf
    fw = fused_window(n, narrowing)
    if fw is not None:
        out["fused_window"] = fw
    return out
