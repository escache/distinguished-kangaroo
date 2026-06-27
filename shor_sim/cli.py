"""Command-line interface for the self-improving Shor simulator."""

from __future__ import annotations

import argparse
import json
import random
import time
from dataclasses import asdict

from .core import ORDER_METHODS, generate_semiprime, multiplicative_order
from .loop import self_improving_shor
from .quantum import estimate_quantum_resources


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shor-sim",
        description=(
            "Autonomous self-improving classical simulation of Shor's algorithm "
            "with +1-bit-per-generation scaling and quantum resource estimation."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run the self-improving loop")
    run.add_argument("--initial-bits", type=int, default=10)
    run.add_argument("--max-bits", type=int, default=28)
    run.add_argument("--max-gens", type=int, default=20)
    run.add_argument("--p-target", type=float, default=0.92)
    run.add_argument("--passes", type=int, default=8, dest="empirical_passes")
    run.add_argument("--suite-window", type=int, default=3)
    run.add_argument("--parallel", action="store_true")
    run.add_argument(
        "--max-order-steps",
        type=int,
        default=None,
        help="cap on period-finding work per trial",
    )
    run.add_argument(
        "--order-method",
        choices=ORDER_METHODS,
        default="bsgs",
        help="order-finding algorithm (default: bsgs, O(sqrt(r)))",
    )
    run.add_argument("--seed", type=int, default=None)
    run.add_argument("--json", action="store_true", help="emit JSON history")

    quantum = sub.add_parser(
        "quantum", help="print quantum resource estimates for a bit length"
    )
    quantum.add_argument("bits", type=int)

    bench = sub.add_parser(
        "bench",
        help="benchmark order-finding methods on a random semiprime",
    )
    bench.add_argument("--bits", type=int, default=24)
    bench.add_argument("--samples", type=int, default=5)
    bench.add_argument("--seed", type=int, default=None)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "quantum":
        est = estimate_quantum_resources(args.bits)
        print(json.dumps(asdict(est), indent=2))
        return 0

    if args.command == "bench":
        return _bench(args)

    if args.command == "run":
        history, params = self_improving_shor(
            initial_bit_length=args.initial_bits,
            p_target=args.p_target,
            max_gens=args.max_gens,
            max_bit=args.max_bits,
            empirical_passes=args.empirical_passes,
            suite_window=args.suite_window,
            parallel=args.parallel,
            max_order_steps=args.max_order_steps,
            order_method=args.order_method,
            seed=args.seed,
            verbose=not args.json,
        )
        if args.json:
            payload = [
                {
                    "generation": r.generation,
                    "bit_length": r.bit_length,
                    "primary_n": r.primary_n,
                    "trials": r.trials,
                    "analysis": asdict(r.analysis),
                    "improvement": asdict(r.improvement),
                    "quantum": asdict(r.quantum),
                }
                for r in history
            ]
            print(json.dumps(payload, indent=2))
        else:
            print(f"\nFinal trial count: {params.trials}")
        return 0

    parser.error("unknown command")
    return 2


def _bench(args) -> int:
    """Compare order-finding methods on random coprime bases of a semiprime."""
    import math

    rng = random.Random(args.seed)
    n = generate_semiprime(args.bits, rng=rng)
    bases = []
    while len(bases) < args.samples:
        a = rng.randrange(2, n - 1)
        if math.gcd(a, n) == 1:
            bases.append(a)

    print(f"benchmark: N={n} ({n.bit_length()} bits), {len(bases)} bases\n")
    header = f"{'method':>6} | {'total time (s)':>14} | {'orders':>30}"
    print(header)
    print("-" * len(header))

    reference = None
    for method in ORDER_METHODS:
        start = time.perf_counter()
        orders = [multiplicative_order(a, n, method=method) for a in bases]
        elapsed = time.perf_counter() - start
        shown = ", ".join(str(o) for o in orders[:4]) + (
            ", ..." if len(orders) > 4 else ""
        )
        print(f"{method:>6} | {elapsed:>14.4f} | {shown:>30}")
        if reference is None:
            reference = orders
        elif orders != reference:
            print("  WARNING: methods disagree on computed orders!")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
