#!/usr/bin/env python3
"""Exhaustively compare BSGS with direct order enumeration for small moduli."""

import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shor_sim.core import multiplicative_order


def direct_order(a: int, n: int) -> int:
    value = 1
    for exponent in range(1, n + 1):
        value = value * a % n
        if value == 1:
            return exponent
    raise AssertionError("a unit must have an order")


def main() -> None:
    checked = 0
    started = time.perf_counter()
    for n in range(3, 501):
        for a in range(1, n):
            if math.gcd(a, n) != 1:
                continue
            expected = direct_order(a, n)
            observed = multiplicative_order(a, n, method="bsgs")
            assert observed == expected, (a, n, expected, observed)
            checked += 1
    elapsed = time.perf_counter() - started
    print(f"checked={checked}")
    print(f"range=3..500")
    print(f"failures=0")
    print(f"elapsed_seconds={elapsed:.6f}")


if __name__ == "__main__":
    main()
