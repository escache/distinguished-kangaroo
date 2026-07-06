#!/usr/bin/env python3
"""Quick CPU benchmark for kangaroo EC backend."""

from __future__ import annotations

import time

from kangaroo_solver.fast_ec import backend_name, scalar_mul
from kangaroo_solver.secp256k1 import G


def bench_scalar_mul(n: int = 5000) -> float:
    t0 = time.perf_counter()
    x = 1
    for i in range(1, n + 1):
        pt = scalar_mul(x + i)
        if pt is None:
            break
    return n / (time.perf_counter() - t0)


def main() -> None:
    print(f"EC backend: {backend_name()}")
    rate = bench_scalar_mul(3000)
    print(f"scalar_mul(G): {rate:,.0f} ops/s")
    print(f"Est. 2^29 phase-3 (~5e8 ops): {5e8/rate/3600:.2f} hours single-core")


if __name__ == "__main__":
    main()
