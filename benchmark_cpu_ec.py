#!/usr/bin/env python3
"""Quick CPU benchmark for kangaroo EC backend (plain vs GLV on python path)."""

from __future__ import annotations

import time

from kangaroo_solver import secp256k1 as py
from kangaroo_solver.ec_decompose import glv_scalar_mul
from kangaroo_solver.fast_ec import backend_name, glv_enabled, scalar_mul


def _bench(fn, n: int) -> float:
    t0 = time.perf_counter()
    for _ in range(n):
        fn()
    return n / (time.perf_counter() - t0)


def main() -> None:
    print(f"EC backend: {backend_name()}  GLV fast_ec={glv_enabled()}")
    k_big = 2**134 + 12345

    rate_small = _bench(lambda: scalar_mul(12345), 2000)
    print(f"fast_ec scalar_mul small k: {rate_small:,.0f} ops/s")

    rate_plain = _bench(lambda: py.scalar_mul(k_big), 400)
    rate_glv = _bench(lambda: glv_scalar_mul(k_big), 400)
    print(f"py scalar_mul ~135b:  {rate_plain:,.0f} ops/s")
    print(f"glv_scalar_mul ~135b: {rate_glv:,.0f} ops/s")
    if rate_plain > 0:
        print(f"GLV speedup (python path): {rate_glv/rate_plain:.2f}x")

    rate = rate_small
    print(f"Est. 2^29 phase-3 (~5e8 ops @ {rate:,.0f}/s): {5e8/rate/3600:.2f} hours single-core")


if __name__ == "__main__":
    main()
