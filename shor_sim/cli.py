"""Command-line interface for the self-improving Shor simulator."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict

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
        help="cap on Brent period-finding steps per trial",
    )
    run.add_argument("--seed", type=int, default=None)
    run.add_argument("--json", action="store_true", help="emit JSON history")

    quantum = sub.add_parser(
        "quantum", help="print quantum resource estimates for a bit length"
    )
    quantum.add_argument("bits", type=int)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "quantum":
        est = estimate_quantum_resources(args.bits)
        print(json.dumps(asdict(est), indent=2))
        return 0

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


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
