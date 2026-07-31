"""Command-line interface for the self-improving Shor simulator."""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from dataclasses import asdict
from pathlib import Path

from .circuit import all_puzzle_circuit_reports, puzzle_circuit_report_by_number
from .core import ORDER_METHODS, factor_fast, generate_semiprime, multiplicative_order, rust_available
from .ecdsa import ECDSA_CANDIDATES as _ECDSA_CANDIDATES
from .loop import self_improving_shor
from .manifest import all_manifests256, manifest256_by_number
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
        "--max-workers",
        type=int,
        default=None,
        help="process-pool worker count when --parallel (default: CPU count)",
    )
    run.add_argument(
        "--chunk-size",
        type=int,
        default=None,
        help="process-pool chunk size when --parallel (default: heuristic)",
    )
    run.add_argument(
        "--max-order-steps",
        type=int,
        default=None,
        help="cap on period-finding work per trial",
    )
    run.add_argument(
        "--order-method",
        choices=ORDER_METHODS,
        default="auto",
        help="order-finding algorithm (default: auto — fastest available)",
    )
    run.add_argument("--seed", type=int, default=None)
    run.add_argument("--json", action="store_true", help="emit JSON history")
    run.add_argument(
        "--jsonl",
        type=str,
        default=None,
        metavar="PATH",
        help="append per-generation structured JSONL records to PATH",
    )
    run.add_argument(
        "--tsv",
        action="store_true",
        help="stream machine-parseable TSV rows to stdout",
    )
    run.add_argument(
        "--plot",
        type=str,
        default=None,
        metavar="PATH",
        help="save trajectory plot PNG to PATH (requires matplotlib)",
    )
    run.add_argument(
        "--initial-trials",
        type=int,
        default=30,
        help="starting trial count (default: 30)",
    )
    run.add_argument(
        "--success-margin",
        type=float,
        default=0.98,
        help="fraction of p_target below which trials increase",
    )
    run.add_argument(
        "--runtime-threshold",
        type=float,
        default=0.05,
        dest="high_runtime_threshold",
        help="mean per-trial seconds above which trials may decrease",
    )
    run.add_argument(
        "--relax-factor",
        type=float,
        default=0.9,
        help="multiplicative shrink when safely reducing trials",
    )

    run.add_argument(
        "--tune-methods",
        action="store_true",
        help="search order-finding methods for the fastest that meets --p-target",
    )
    run.add_argument(
        "--candidate-methods",
        nargs="+",
        choices=ORDER_METHODS,
        default=None,
        metavar="METHOD",
        help="methods considered by --tune-methods (default: all available)",
    )
    run.add_argument(
        "--method-policy",
        choices=("greedy", "ucb"),
        default="greedy",
        help="method-selection policy when tuning methods (default: greedy)",
    )
    run.add_argument(
        "--ucb-c",
        type=float,
        default=2**0.5,
        help="UCB exploration coefficient (default: sqrt(2))",
    )
    run.add_argument(
        "--tune-order-steps",
        action="store_true",
        help="adaptively tune the period-finding step cap",
    )
    run.add_argument(
        "--order-steps-shrink",
        type=float,
        default=0.7,
        help="multiplicative shrink when target is met but runtime is high",
    )
    run.add_argument(
        "--order-steps-grow",
        type=float,
        default=1.5,
        help="multiplicative growth when aggregate success is low",
    )
    run.add_argument(
        "--order-steps-floor",
        type=int,
        default=1,
        help="minimum adaptive period-finding step cap",
    )
    run.add_argument(
        "--no-smoothing",
        action="store_false",
        dest="smooth_p_hat",
        help="disable EWMA smoothing of p_hat across generations",
    )
    run.add_argument(
        "--p-hat-alpha",
        type=float,
        default=0.5,
        help="EWMA weight of the newest p_hat sample (default: 0.5)",
    )
    run.add_argument(
        "--early-stop",
        action="store_true",
        help="stop once trials, p_hat and method plateau",
    )
    run.add_argument(
        "--patience",
        type=int,
        default=3,
        help="stable generations required by --early-stop (default: 3)",
    )
    run.add_argument(
        "--stability-tol",
        type=float,
        default=0.01,
        help="max p_hat drift still counted as stable (default: 0.01)",
    )
    run.add_argument(
        "--fixed-ramp",
        action="store_false",
        dest="adaptive_ramp",
        help="use the legacy +1-bit-per-generation ramp",
    )
    run.add_argument(
        "--max-bit-step",
        type=int,
        default=4,
        help="largest adaptive bit-length increment (default: 4)",
    )
    run.add_argument(
        "--ramp-time-threshold",
        type=float,
        default=0.05,
        help="per-trial seconds at which the bit ramp stops advancing",
    )

    ecdsa = sub.add_parser(
        "ecdsa",
        help="self-improving secp256k1 ECDLP key-recovery simulation",
    )
    ecdsa.add_argument("--initial-bits", type=int, default=20)
    ecdsa.add_argument("--max-bits", type=int, default=80)
    ecdsa.add_argument("--max-gens", type=int, default=20)
    ecdsa.add_argument("--p-target", type=float, default=0.92)
    ecdsa.add_argument("--passes", type=int, default=4, dest="empirical_passes")
    ecdsa.add_argument("--seed", type=int, default=None)
    ecdsa.add_argument("--initial-trials", type=int, default=30)
    ecdsa.add_argument(
        "--method",
        choices=_ECDSA_CANDIDATES,
        default="bsgs",
        help="initial discrete-log method (default: bsgs)",
    )
    ecdsa.add_argument(
        "--tune-methods",
        action="store_true",
        help="search ECDLP methods for the fastest that meets --p-target",
    )
    ecdsa.add_argument(
        "--candidate-methods",
        nargs="+",
        choices=_ECDSA_CANDIDATES,
        default=None,
        metavar="METHOD",
        help="methods considered by --tune-methods (default: all)",
    )
    ecdsa.add_argument(
        "--method-policy",
        choices=("greedy", "ucb"),
        default="greedy",
        help="method-selection policy when tuning methods (default: greedy)",
    )
    ecdsa.add_argument(
        "--ucb-c",
        type=float,
        default=2**0.5,
        help="UCB exploration coefficient (default: sqrt(2))",
    )
    ecdsa.add_argument(
        "--runtime-threshold",
        type=float,
        default=0.05,
        dest="high_runtime_threshold",
        help="mean per-trial seconds above which trials may decrease",
    )
    ecdsa.add_argument(
        "--relax-factor",
        type=float,
        default=0.9,
        help="multiplicative shrink when safely reducing trials",
    )
    ecdsa.add_argument(
        "--p-hat-alpha",
        type=float,
        default=0.5,
        help="EWMA weight of the newest p_hat sample (default: 0.5)",
    )
    ecdsa.add_argument(
        "--max-bit-step",
        type=int,
        default=4,
        help="largest adaptive bit-length increment (default: 4)",
    )
    ecdsa.add_argument(
        "--ramp-time-threshold",
        type=float,
        default=10.0,
        help="per-trial seconds at which the bit ramp stops advancing",
    )
    ecdsa.add_argument(
        "--early-stop",
        action="store_true",
        help="stop once trials, p_hat and method plateau",
    )
    ecdsa.add_argument("--patience", type=int, default=3)
    ecdsa.add_argument("--stability-tol", type=float, default=0.01)
    ecdsa.add_argument("--json", action="store_true", help="emit JSON history")
    ecdsa.add_argument(
        "--tsv",
        action="store_true",
        help="stream machine-parseable TSV rows to stdout",
    )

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

    factor = sub.add_parser("factor", help="factor an integer with the fastest path")
    factor.add_argument("n", type=int)
    factor.add_argument("--seed", type=int, default=None)
    factor.add_argument(
        "--method",
        choices=("fast", "shor"),
        default="fast",
        help="fast = Pollard rho + Shor fallback; shor = single Shor trial",
    )

    circuit = sub.add_parser(
        "circuit",
        help="build a Shor quantum circuit or emit per-puzzle resource estimates",
    )
    circuit.add_argument(
        "--puzzle",
        type=int,
        default=None,
        help="puzzle number (1-160)",
    )
    circuit.add_argument(
        "--all",
        action="store_true",
        help="emit reports for every puzzle in puzzle_targets.csv",
    )
    circuit.add_argument(
        "--resources",
        action="store_true",
        help="emit lightweight resource estimates instead of building a circuit",
    )
    circuit.add_argument(
        "--key",
        type=str,
        default=None,
        help="32-byte private key as 64-char hex (overrides --puzzle)",
    )
    circuit.add_argument(
        "--bits",
        type=int,
        default=256,
        help="target circuit width in bits (default: 256 / 32 bytes)",
    )
    circuit.add_argument(
        "--expand",
        action="store_true",
        help="expand explicit gates (only feasible for small keys / N)",
    )
    circuit.add_argument(
        "--openqasm",
        type=str,
        default=None,
        metavar="PATH",
        help="write OpenQASM 2.0 to PATH (requires --expand on small N)",
    )
    circuit.add_argument(
        "--json",
        action="store_true",
        help="emit circuit manifest or resource report as JSON",
    )
    circuit.add_argument(
        "--list-known",
        action="store_true",
        help="list all known puzzle private keys and exit",
    )

    manifest = sub.add_parser(
        "manifest",
        help="256-bit Shor factoring circuit manifest for a Bitcoin puzzle",
    )
    manifest.add_argument("--puzzle", type=int, help="Bitcoin puzzle number (1-160)")
    manifest.add_argument(
        "--all",
        action="store_true",
        help="emit manifests for every puzzle in puzzle_targets.csv",
    )
    manifest.add_argument(
        "--out-dir",
        type=Path,
        help="write per-puzzle JSON files to this directory",
    )
    manifest.add_argument("--json", action="store_true", help="emit JSON to stdout")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "quantum":
        est = estimate_quantum_resources(args.bits)
        _print_quantum(est)
        return 0

    if args.command == "bench":
        return _bench(args)

    if args.command == "factor":
        rng = random.Random(args.seed)
        if args.method == "fast":
            res = factor_fast(args.n, rng=rng)
        else:
            from .core import factor_with_shor

            res = factor_with_shor(args.n, rng=rng)
        status = "OK" if res.success else "FAIL"
        print(
            f"{status}  n={res.n}  factor={res.factor}  "
            f"time={res.elapsed:.6f}s  reason={res.reason}"
        )
        return 0 if res.success else 1

    if args.command == "circuit":
        return _circuit(args)

    if args.command == "manifest":
        return _manifest(args)

    if args.command == "ecdsa":
        from .ecdsa import self_improving_ecdsa

        if args.tsv and args.json:
            parser.error("--tsv and --json are mutually exclusive")

        ecdsa_tsv_columns = [
            "generation",
            "bit_length",
            "public_key",
            "trials",
            "bit_step",
            "agg_success",
            "per_trial_success",
            "p_hat",
            "raw_p_hat",
            "optimal_trials",
            "mean_time_ms",
            "wall_time_s",
            "cumulative_time_s",
            "method",
            "new_method",
            "method_reason",
            "logical_qubits",
            "converged",
        ]
        ecdsa_cumulative = 0.0

        def _ecdsa_tsv_row(record) -> str:
            a = record.analysis
            i = record.improvement
            aggregate = 1.0 - (1.0 - a.p_hat) ** i.old_trials
            nonlocal ecdsa_cumulative
            ecdsa_cumulative += record.wall_time_s
            fields = [
                str(record.generation),
                str(record.bit_length),
                record.public_key,
                str(record.trials),
                str(record.bit_step),
                f"{aggregate:.6f}",
                f"{a.success_rate:.6f}",
                f"{a.p_hat:.6f}",
                f"{a.raw_p_hat:.6f}",
                str(a.optimal_trials),
                f"{a.mean_time * 1e3:.6f}",
                f"{record.wall_time_s:.6f}",
                f"{ecdsa_cumulative:.6f}",
                record.method,
                i.new_method,
                i.method_reason.replace("\t", " ").replace("\n", " "),
                str(record.quantum.logical_qubits),
                str(record.converged),
            ]
            return "\t".join(fields)

        def _on_ecdsa_generation(record) -> None:
            if args.tsv:
                if record.generation == 1:
                    print("\t".join(ecdsa_tsv_columns))
                print(_ecdsa_tsv_row(record))

        history, params = self_improving_ecdsa(
            initial_bit_length=args.initial_bits,
            p_target=args.p_target,
            max_gens=args.max_gens,
            max_bit=args.max_bits,
            empirical_passes=args.empirical_passes,
            seed=args.seed,
            verbose=not args.json and not args.tsv,
            initial_trials=args.initial_trials,
            method=args.method,
            tune_methods=args.tune_methods,
            candidate_methods=args.candidate_methods,
            method_policy=args.method_policy,
            ucb_c=args.ucb_c,
            high_runtime_threshold=args.high_runtime_threshold,
            relax_factor=args.relax_factor,
            p_hat_alpha=args.p_hat_alpha,
            early_stop=args.early_stop,
            patience=args.patience,
            stability_tol=args.stability_tol,
            max_bit_step=args.max_bit_step,
            ramp_time_threshold=args.ramp_time_threshold,
            on_generation=_on_ecdsa_generation if (args.tsv) else None,
        )
        if args.json:
            payload = [
                {
                    "generation": r.generation,
                    "bit_length": r.bit_length,
                    "public_key": r.public_key,
                    "trials": r.trials,
                    "method": r.method,
                    "bit_step": r.bit_step,
                    "converged": r.converged,
                    "analysis": asdict(r.analysis),
                    "improvement": asdict(r.improvement),
                    "quantum": asdict(r.quantum),
                }
                for r in history
            ]
            print(json.dumps(payload, indent=2))
        elif not args.tsv:
            print(f"Final method: {params.method}")
            print(f"Final trials: {params.trials}")
            print(f"Generations: {len(history)}")
            print(f"Final bits: {history[-1].bit_length}")
        return 0

    if args.command == "run":
        from .reporting import append_jsonl, plot_trajectories, print_trajectory_table

        if args.tsv and args.json:
            parser.error("--tsv and --json are mutually exclusive")

        jsonl_buffer: list = []
        cumulative_time = 0.0

        TSV_COLUMNS = [
            "generation",
            "bit_length",
            "primary_n",
            "trials",
            "bit_step",
            "agg_success",
            "per_trial_success",
            "p_hat",
            "raw_p_hat",
            "optimal_trials",
            "mean_time_ms",
            "wall_time_s",
            "cumulative_time_s",
            "order_method",
            "new_order_method",
            "max_order_steps",
            "method_reason",
            "order_steps_reason",
            "logical_qubits",
            "converged",
        ]

        def _tsv_row(record) -> str:
            a = record.analysis
            i = record.improvement
            aggregate = 1.0 - (1.0 - a.p_hat) ** i.old_trials
            nonlocal cumulative_time
            cumulative_time += record.wall_time_s
            fields = [
                str(record.generation),
                str(record.bit_length),
                str(record.primary_n),
                str(record.trials),
                str(record.bit_step),
                f"{aggregate:.6f}",
                f"{a.success_rate:.6f}",
                f"{a.p_hat:.6f}",
                f"{a.raw_p_hat:.6f}",
                str(a.optimal_trials),
                f"{a.mean_time * 1e3:.6f}",
                f"{record.wall_time_s:.6f}",
                f"{cumulative_time:.6f}",
                record.order_method,
                i.new_method,
                str(i.new_max_order_steps),
                i.method_reason.replace("\t", " ").replace("\n", " "),
                i.order_steps_reason.replace("\t", " ").replace("\n", " "),
                str(record.quantum.logical_qubits),
                str(record.converged),
            ]
            return "\t".join(fields)

        def _on_generation(record) -> None:
            if args.tsv:
                if record.generation == 1:
                    print("\t".join(TSV_COLUMNS))
                print(_tsv_row(record))
            if args.jsonl:
                jsonl_buffer.append(record)

        history, params = self_improving_shor(
            initial_bit_length=args.initial_bits,
            p_target=args.p_target,
            max_gens=args.max_gens,
            max_bit=args.max_bits,
            empirical_passes=args.empirical_passes,
            suite_window=args.suite_window,
            parallel=args.parallel,
            max_workers=args.max_workers,
            chunk_size=args.chunk_size,
            max_order_steps=args.max_order_steps,
            order_method=args.order_method,
            seed=args.seed,
            verbose=not args.json and not args.tsv,
            initial_trials=args.initial_trials,
            success_margin=args.success_margin,
            high_runtime_threshold=args.high_runtime_threshold,
            relax_factor=args.relax_factor,
            tune_methods=args.tune_methods,
            candidate_methods=args.candidate_methods,
            method_policy=args.method_policy,
            ucb_c=args.ucb_c,
            tune_order_steps=args.tune_order_steps,
            order_steps_shrink=args.order_steps_shrink,
            order_steps_grow=args.order_steps_grow,
            order_steps_floor=args.order_steps_floor,
            smooth_p_hat=args.smooth_p_hat,
            p_hat_alpha=args.p_hat_alpha,
            early_stop=args.early_stop,
            patience=args.patience,
            stability_tol=args.stability_tol,
            adaptive_ramp=args.adaptive_ramp,
            max_bit_step=args.max_bit_step,
            ramp_time_threshold=args.ramp_time_threshold,
            on_generation=_on_generation if (args.jsonl or args.tsv) else None,
        )
        if args.jsonl and jsonl_buffer:
            out = append_jsonl(args.jsonl, jsonl_buffer)
            if not args.json and not args.tsv:
                print(f"JSONL log written to: {out}")
        if args.plot:
            plot_path = plot_trajectories(history, args.plot, p_target=args.p_target)
            if plot_path is not None and not args.json and not args.tsv:
                print(f"Trajectory plot saved to: {plot_path}")
        if args.json:
            payload = [
                {
                    "generation": r.generation,
                    "bit_length": r.bit_length,
                    "primary_n": r.primary_n,
                    "trials": r.trials,
                    "wall_time_s": r.wall_time_s,
                    "order_method": r.order_method,
                    "bit_step": r.bit_step,
                    "converged": r.converged,
                    "analysis": asdict(r.analysis),
                    "improvement": asdict(r.improvement),
                    "quantum": asdict(r.quantum),
                }
                for r in history
            ]
            print(json.dumps(payload, indent=2))
        elif not args.tsv:
            print_trajectory_table(history)
            print(f"\nFinal trial count: {params.trials}")
            print(f"Final order method: {params.order_method}")
        return 0

    parser.error("unknown command")
    return 2


def _circuit(args) -> int:
    from .bitcoin import get_key_target, load_known_keys
    from .circuit import build_bitcoin_shor_circuit, export_openqasm_file, manifest_json

    if args.list_known:
        keys = load_known_keys()
        print(f"Known puzzle private keys: {len(keys)}")
        for t in keys[:10]:
            print(
                f"  puzzle #{t.puzzle_number:3d}  key=0x{t.private_key_hex}  "
                f"N={t.n.bit_length()}b"
            )
        if len(keys) > 10:
            print(f"  ... and {len(keys) - 10} more")
        return 0

    if args.resources or args.all:
        if args.all:
            reports = all_puzzle_circuit_reports()
            if args.json:
                print(json.dumps(reports, indent=2))
            else:
                for report in reports:
                    _print_circuit_summary(report)
            return 0

        if args.puzzle is None:
            print("Specify --puzzle N or --all with --resources", file=sys.stderr)
            return 2

        try:
            report = puzzle_circuit_report_by_number(args.puzzle)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 1

        if args.json:
            print(json.dumps(report, indent=2))
        else:
            _print_circuit_summary(report)
        return 0

    if args.key:
        private_key = int(args.key, 16)
    elif args.puzzle is not None:
        target = get_key_target(args.puzzle)
        if target is None:
            print(f"puzzle #{args.puzzle} has no known private key in puzzle_targets.csv")
            return 1
        private_key = target.private_key
    else:
        print("specify --puzzle N, --key <hex>, --all --resources, or --list-known")
        return 2

    circuit = build_bitcoin_shor_circuit(
        private_key,
        bit_length=args.bits,
        expand_gates=args.expand if args.bits <= 12 else False,
    )

    if args.expand and args.bits > 12:
        print(
            "note: --expand ignored for bit_length > 12; "
            "use --bits 12 for explicit OpenQASM gate export",
            file=sys.stderr,
        )

    if args.json:
        print(manifest_json(circuit))
    else:
        _print_circuit(circuit)

    if args.openqasm:
        export_openqasm_file(circuit, args.openqasm)
        print(f"\nOpenQASM written to {args.openqasm}")

    return 0


def _print_circuit_summary(report: dict) -> None:
    circuit = report["circuit"]
    print(
        f"puzzle {report['puzzle']:>3}  bits={report['bits']:>3}  "
        f"solved={str(report['solved']):<5}  "
        f"logical_qubits={circuit['logical_qubits']:>6,}  "
        f"physical_qubits={circuit['physical_qubits']:>10,}  "
        f"depth={circuit['circuit_depth_toffoli']:>8,}"
    )


def _print_circuit(circuit) -> None:
    from .circuit import circuit_manifest

    m = circuit_manifest(circuit)
    b = m["bit_length"]
    print(f"\nShor quantum circuit — {b}-bit ({b // 8}-byte) semiprime")
    print("=" * 55)
    print(f"  Private key (hex)     : {m['metadata'].get('private_key_hex', 'n/a')}")
    print(f"  N (hex)               : {m['n_hex']}")
    print(f"  Base a                : {m['base']}")
    print(f"  Counting register     : {m['registers']['counting_qubits']:>6} qubits")
    print(f"  Work register         : {m['registers']['work_qubits']:>6} qubits")
    print(f"  Total qubits          : {m['registers']['total_qubits']:>6}")
    qr = m["quantum_resources"]
    print(f"  Est. logical qubits   : {qr['logical_qubits']:>12,}")
    print(f"  Est. physical qubits  : {qr['physical_qubits']:>12,}")
    print(f"  Est. Toffoli gates    : {qr['total_gates']:>12,}")
    if m["is_expanded"]:
        print(f"  Expanded gate count   : {m['gate_count_expanded']:>12,}")
    else:
        print("  Gate expansion        : structural only (use --expand for small N)")


def _manifest(args) -> int:
    if args.all:
        manifests = all_manifests256()
        if args.out_dir is not None:
            args.out_dir.mkdir(parents=True, exist_ok=True)
            for manifest in manifests:
                path = args.out_dir / f"puzzle_{manifest['puzzle']:03d}.json"
                path.write_text(json.dumps(manifest, indent=2))
            print(f"wrote {len(manifests)} manifests to {args.out_dir}", file=sys.stderr)
        if args.json:
            print(json.dumps(manifests, indent=2))
        elif args.out_dir is None:
            for manifest in manifests:
                _print_manifest_summary(manifest)
        return 0

    if args.puzzle is None:
        print("Specify --puzzle N or --all", file=sys.stderr)
        return 2

    try:
        manifest = manifest256_by_number(args.puzzle)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if args.out_dir is not None:
        args.out_dir.mkdir(parents=True, exist_ok=True)
        path = args.out_dir / f"puzzle_{manifest['puzzle']:03d}.json"
        path.write_text(json.dumps(manifest, indent=2))
        print(f"wrote {path}", file=sys.stderr)

    if args.json or args.out_dir is None:
        print(json.dumps(manifest, indent=2))
    return 0


def _print_manifest_summary(manifest: dict) -> None:
    qr = manifest["quantum_resources"]
    print(
        f"puzzle {manifest['puzzle']:>3}  "
        f"bit_length={manifest['bit_length']:>3}  "
        f"n_bits={manifest['n'].bit_length():>3}  "
        f"logical_qubits={qr['logical_qubits']:>6,}  "
        f"counting={manifest['registers']['counting_qubits']:>3}"
    )


def _print_quantum(est) -> None:
    from .quantum import _fmt_time
    b = est.bit_length
    print(f"\nQuantum resources for {b}-bit ({b//8}-byte) integer factoring")
    print("=" * 55)
    print(f"  Logical qubits        : {est.logical_qubits:>12,}")
    print(f"  Code distance (d)     : {est.code_distance:>12,}")
    print(f"  Physical qubits       : {est.physical_qubits:>12,}")
    print(f"  Toffoli gates (mod-exp): {est.mod_exp_gates:>12,}")
    print(f"  QFT gates             : {est.qft_gates:>12,}")
    print(f"  Total gates           : {est.total_gates:>12,}")
    print(f"  Circuit depth (layers): {est.circuit_depth_toffoli:>12,}")
    print(f"  Toffoli time (cycles) : {est.toffoli_cycles:>12.1f}")
    print()
    print(f"  {'Platform':<20} {'cycle':>8}  {'depth-limited':>16}  {'sequential':>16}")
    print(f"  {'-'*20}  {'-'*8}  {'-'*16}  {'-'*16}")
    for p in est.platforms.values():
        print(
            f"  {p.name:<20} {p.cycle_time_us:>6.0f}µs"
            f"  {p.time_depth_human:>16}"
            f"  {p.time_sequential_human:>16}"
        )
    print()
    print("  depth-limited  = enough parallel T-factories to run each circuit")
    print("                   layer in one Toffoli time (many-qubit regime).")
    print("  sequential     = single T-factory; minimum-qubit extreme.")
    print()
    print("  Reference: Gidney & Ekerå (2021) estimate ~8 hr for 2048-bit RSA")
    print("  with 20M qubits, d=27, 1µs cycles (windowed arithmetic; ~log(b)x")
    print("  fewer gates than this textbook b³ model).")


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
    methods = [
        m
        for m in ORDER_METHODS
        if m not in ("auto",)
        and (m != "rust" or rust_available())
    ]
    for method in methods:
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
