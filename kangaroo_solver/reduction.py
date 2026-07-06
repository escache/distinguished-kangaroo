"""Minimal range-reduction helpers for Pollard kangaroo."""

from __future__ import annotations

import math


def optimal_dp_bits(width: int) -> int:
    """Heuristic DP mask bits: ~½·log₂(width), clamped for table size."""
    w = max(width, 1)
    target = max(8, int(math.log2(w) // 2) - 3)
    return min(22, max(10, target))


def dp_storage_key(x: int) -> int:
    """Distinguished points keyed by x (negation preserves x)."""
    return x
