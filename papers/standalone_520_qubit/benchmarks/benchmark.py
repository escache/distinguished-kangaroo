#!/usr/bin/env python3
"""Reproducible timing benchmarks for ``shor_sim``.

Produces two tables:

1. **order finding** -- mean wall-clock per multiplicative-order computation for
   the BSGS (``O(sqrt(r))``) and Brent (``Theta(r)``) finders across bit lengths;
2. **loop empirical time** -- per-generation empirical-subprocess wall-clock for
   the serial and chunked-parallel paths.

Usage::

    python benchmarks/benchmark.py                 # both tables, default sizes
    python benchmarks/benchmark.py --which order    # just the order-finding table
    python benchmarks/benchmark.py --which loop     # just the loop table
    python benchmarks/benchmark.py --markdown       # emit GitHub-flavoured tables
    python benchmarks/benchmark.py --seed 2026 --samples 25

Brent is ``Theta(r)`` so it is only timed up to ``--brent-max-bits`` (default 26);
beyond that it would walk cycles of hundreds of millions of elements.
"""

from __future__ import annotations

import argparse
import math
import os
import random
import sys
import time

# Allow running directly (``python benchmarks/benchmark.py``) without installing.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shor_sim.core import generate_semiprime, multiplicative_order  # noqa: E402
from shor_sim.empirical import run_empirical_subprocess  # noqa: E402


def _coprime_bases(n: int, count: int, rng: random.Random) -> list[int]:
    bases: list[int] = []
    while len(bases) < count:
        a = rng.randrange(2, n - 1)
        if math.gcd(a, n) == 1:
            bases.append(a)
    return bases


def _fmt_row(cells: list[str], widths: list[int], markdown: bool) -> str:
    if markdown:
        return "| " + " | ".join(c for c in cells) + " |"
    return " | ".join(c.rjust(w) for c, w in zip(cells, widths))


def _print_table(
    title: str, header: list[str], rows: list[list[str]], markdown: bool
) -> None:
    print(title + "\n")
    widths = [
        max(len(header[i]), *(len(r[i]) for r in rows)) if rows else len(header[i])
        for i in range(len(header))
    ]
    print(_fmt_row(header, widths, markdown))
    if markdown:
        print("| " + " | ".join("---" for _ in header) + " |")
    else:
        print("-" * (sum(widths) + 3 * (len(header) - 1)))
    for r in rows:
        print(_fmt_row(r, widths, markdown))
    print()


def bench_order(
    bit_sizes: list[int],
    samples: int,
    brent_max_bits: int,
    seed: int,
    markdown: bool,
) -> None:
    rng = random.Random(seed)
    header = [
        "bits",
        "N",
        "bases",
        "BSGS ms/order",
        "Brent ms/order",
        "speedup",
    ]
    rows: list[list[str]] = []
    for bits in bit_sizes:
        n = generate_semiprime(bits, rng=rng)
        bases = _coprime_bases(n, samples, rng)

        t = time.perf_counter()
        rs = [multiplicative_order(a, n, method="bsgs") for a in bases]
        bsgs_ms = (time.perf_counter() - t) / len(bases) * 1e3
        assert all(pow(a, r, n) == 1 for a, r in zip(bases, rs))

        if bits <= brent_max_bits:
            t = time.perf_counter()
            rb = [multiplicative_order(a, n, method="brent") for a in bases]
            brent_ms = (time.perf_counter() - t) / len(bases) * 1e3
            assert rb == rs, "BSGS and Brent disagree on computed orders"
            brent_cell = f"{brent_ms:.3f}"
            speed_cell = f"{brent_ms / bsgs_ms:.0f}x"
        else:
            brent_cell = "(intractable)"
            speed_cell = "-"

        rows.append(
            [
                str(bits),
                str(n),
                str(len(bases)),
                f"{bsgs_ms:.3f}",
                brent_cell,
                speed_cell,
            ]
        )
    _print_table(
        "## Order finding: mean wall-clock per order computation",
        header,
        rows,
        markdown,
    )


def bench_loop(
    bit_sizes: list[int],
    trials: int,
    passes: int,
    seed: int,
    markdown: bool,
) -> None:
    header = ["bits", "serial ms", "parallel ms", "parallel speedup"]
    rows: list[list[str]] = []
    for bits in bit_sizes:
        rng = random.Random(seed)
        suite = [generate_semiprime(bits, rng=rng) for _ in range(passes)]

        t = time.perf_counter()
        run_empirical_subprocess(suite, trials, parallel=False, seed=1)
        serial_ms = (time.perf_counter() - t) * 1e3

        t = time.perf_counter()
        run_empirical_subprocess(suite, trials, parallel=True, seed=1)
        parallel_ms = (time.perf_counter() - t) * 1e3

        rows.append(
            [
                str(bits),
                f"{serial_ms:.1f}",
                f"{parallel_ms:.1f}",
                f"{serial_ms / parallel_ms:.2f}x",
            ]
        )
    _print_table(
        f"## Self-improving loop: per-generation empirical time "
        f"({trials} trials x {passes} passes)",
        header,
        rows,
        markdown,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--which",
        choices=["order", "loop", "both"],
        default="both",
        help="which benchmark to run",
    )
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--samples", type=int, default=25)
    parser.add_argument("--brent-max-bits", type=int, default=26)
    parser.add_argument("--trials", type=int, default=30)
    parser.add_argument("--passes", type=int, default=5)
    parser.add_argument(
        "--order-bits",
        type=int,
        nargs="+",
        default=[16, 20, 24, 26, 28, 30, 32, 34, 36],
    )
    parser.add_argument(
        "--loop-bits",
        type=int,
        nargs="+",
        default=[20, 24, 28, 30, 32, 34],
    )
    parser.add_argument(
        "--markdown",
        action="store_true",
        help="emit GitHub-flavoured markdown tables",
    )
    args = parser.parse_args(argv)

    if args.which in ("order", "both"):
        bench_order(
            args.order_bits,
            args.samples,
            args.brent_max_bits,
            args.seed,
            args.markdown,
        )
    if args.which in ("loop", "both"):
        bench_loop(
            args.loop_bits, args.trials, args.passes, args.seed, args.markdown
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
