#!/usr/bin/env python3
"""Controlled backend matrix for the canonical classical order finders.

This measures only the `multiplicative_order` call on deterministic generated
semiprimes. It is deliberately not a quantum benchmark and writes both a JSON
record and a compact Markdown table for audit.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import time
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path

from shor_sim import core
from shor_sim.core import generate_semiprime, multiplicative_order, rust_available


@dataclass(frozen=True)
class BackendResult:
    bits: int
    n: int
    base: int
    backend: str
    repetitions: int
    order: int
    median_s: float
    mean_s: float
    stdev_s: float
    samples_s: list[float]


@contextmanager
def _gmp_mode(enabled: bool):
    """Temporarily choose Python-native or gmpy2 arithmetic for BSGS."""
    old = core._HAVE_GMPY2
    core._HAVE_GMPY2 = enabled
    try:
        yield
    finally:
        core._HAVE_GMPY2 = old


def _base_for(n: int, rng: random.Random) -> int:
    while True:
        candidate = rng.randrange(2, n - 1)
        if math.gcd(candidate, n) == 1:
            return candidate


def _measure(bits: int, n: int, base: int, backend: str, repetitions: int) -> BackendResult:
    samples: list[float] = []
    with _gmp_mode(backend == "gmpy2"):
        method = "rust" if backend == "rust" else "bsgs"
        # Warm-up avoids measuring initial import/allocator work as the backend.
        warm = multiplicative_order(base, n, method=method)
        if warm is None or pow(base, warm, n) != 1:
            raise RuntimeError(f"{backend} failed order invariant for N={n}")
        for _ in range(repetitions):
            start = time.perf_counter_ns()
            order = multiplicative_order(base, n, method=method)
            elapsed = (time.perf_counter_ns() - start) / 1e9
            if order != warm or pow(base, order, n) != 1:
                raise RuntimeError(f"{backend} produced inconsistent order for N={n}")
            samples.append(elapsed)
    return BackendResult(
        bits=bits, n=n, base=base, backend=backend, repetitions=repetitions,
        order=warm, median_s=statistics.median(samples), mean_s=statistics.fmean(samples),
        stdev_s=statistics.stdev(samples) if len(samples) > 1 else 0.0,
        samples_s=samples,
    )


def run_matrix(bits: list[int], repetitions: int, seed: int) -> list[BackendResult]:
    if repetitions < 2:
        raise ValueError("repetitions must be at least 2")
    rng = random.Random(seed)
    backends = ["python"]
    if core._HAVE_GMPY2:
        backends.append("gmpy2")
    if rust_available():
        backends.append("rust")
    results: list[BackendResult] = []
    for width in bits:
        n = generate_semiprime(width, rng=rng)
        base = _base_for(n, rng)
        results.extend(_measure(width, n, base, backend, repetitions) for backend in backends)
    return results


def _markdown(results: list[BackendResult]) -> str:
    lines = [
        "# Classical order-finding backend matrix", "",
        "| Bits | N | Base | Backend | Order | Median (ms) | Mean ± stdev (ms) |", "|---:|---:|---:|---|---:|---:|---:|",
    ]
    for row in results:
        lines.append(
            f"| {row.bits} | {row.n} | {row.base} | {row.backend} | {row.order} | "
            f"{row.median_s * 1e3:.4f} | {row.mean_s * 1e3:.4f} ± {row.stdev_s * 1e3:.4f} |"
        )
    lines.extend([
        "", "All rows use exact integer arithmetic and identical N/base within each bit width.",
        "Timing is local-machine evidence only; it does not compare to quantum hardware or establish asymptotic complexity.",
    ])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bits", type=int, nargs="+", default=[18, 22, 26, 30])
    parser.add_argument("--repetitions", type=int, default=7)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--json-out", type=Path, required=True)
    parser.add_argument("--markdown-out", type=Path, required=True)
    args = parser.parse_args()
    results = run_matrix(args.bits, args.repetitions, args.seed)
    args.json_out.write_text(json.dumps([asdict(item) for item in results], indent=2) + "\n")
    args.markdown_out.write_text(_markdown(results))
    print(_markdown(results), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
