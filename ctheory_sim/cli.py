"""Command-line interface for the self-improving C-Theory simulator."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .improvement import Parameters
from .loop import self_improving_ctheory
from .reporting import append_jsonl, generation_to_dict, print_trajectory_table


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ctheory-sim",
        description=(
            "Autonomous self-improving blind hunt simulation for the C-Theory "
            "pipeline — measure, analyse, and tune hunt parameters each generation."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="run the self-improving loop")
    run.add_argument("--initial-min-n", type=int, default=67)
    run.add_argument("--max-min-n", type=int, default=105)
    run.add_argument("--max-n", type=int, default=130)
    run.add_argument("--max-gens", type=int, default=12)
    run.add_argument("--p-target", type=float, default=0.85)
    run.add_argument("--suite-window", type=int, default=4)
    run.add_argument("--tier", default="focus", choices=("minimal", "focus", "quick", "normal", "wide"))
    run.add_argument("--initial-delta2", type=int, default=16)
    run.add_argument("--initial-r2-pct", type=float, default=0.03)
    run.add_argument("--initial-slots", type=int, default=96)
    run.add_argument("--success-margin", type=float, default=0.95)
    run.add_argument("--slot-threshold", type=int, default=128, dest="high_cost_slot_threshold")
    run.add_argument("--json", action="store_true", help="emit JSON history on stdout")
    run.add_argument("--jsonl", type=str, default=None, metavar="PATH")
    run.add_argument("-v", "--verbose", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "run":
        initial = Parameters(
            max_delta2_hints=args.initial_delta2,
            r2_pct=args.initial_r2_pct,
            max_slots=args.initial_slots,
            tier=args.tier,
        )
        on_gen = None
        if args.jsonl:
            path = Path(args.jsonl)

            def on_gen(record):
                append_jsonl(path, [record])

        history, final = self_improving_ctheory(
            initial_min_n=args.initial_min_n,
            max_min_n=args.max_min_n,
            max_n=args.max_n,
            p_target=args.p_target,
            max_gens=args.max_gens,
            suite_window=args.suite_window,
            verbose=args.verbose,
            initial_params=initial,
            success_margin=args.success_margin,
            high_cost_slot_threshold=args.high_cost_slot_threshold,
            on_generation=on_gen,
        )
        print_trajectory_table(history)
        if args.json:
            payload = {
                "history": [generation_to_dict(r) for r in history],
                "final_params": asdict(final),
            }
            json.dump(payload, sys.stdout, indent=2)
            sys.stdout.write("\n")
        if args.jsonl:
            print(f"Appended {len(history)} generations to {args.jsonl}")
        return 0

    parser.error(f"unknown command {args.command!r}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
