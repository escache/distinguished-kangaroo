"""Exact nested-cube-root domain checks; no target-key assumptions."""

import json


def icbrt(n):
    lo, hi = 0, 1 << ((n.bit_length() + 2) // 3)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if mid ** 3 <= n:
            lo = mid
        else:
            hi = mid - 1
    return lo


def intersection_size(lo, hi, start, end):
    return max(0, min(hi, end) - max(lo, start) + 1)


def check(index):
    lo, hi = 2 ** (index - 1), 2 ** index - 1
    a, b = icbrt(lo), icbrt(hi)
    c, d = icbrt(a), icbrt(b)
    buckets = [
        {"R2": s, "keys": intersection_size(lo, hi, s ** 9, (s + 1) ** 9 - 1)}
        for s in range(c, d + 1)
    ]
    assert sum(bucket["keys"] for bucket in buckets) == hi - lo + 1
    total = rejected = 0
    for r in range(a, b + 1):
        size = intersection_size(lo, hi, r ** 3, (r + 1) ** 3 - 1)
        total += size
        rejected += size == 0
    assert total == hi - lo + 1
    return {
        "index": index,
        "key_count": hi - lo + 1,
        "R1_range": [a, b],
        "R1_count": b - a + 1,
        "R2_count": d - c + 1,
        "R3_range": [icbrt(c), icbrt(d)],
        "R1_roots_rejected_by_bounds": rejected,
        "partition_verified": True,
        "R2_buckets": buckets,
    }


if __name__ == "__main__":
    print(json.dumps([check(i) for i in range(71, 76)], indent=2))
