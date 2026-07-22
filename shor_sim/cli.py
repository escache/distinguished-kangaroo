"""Command-line interface for the self-improving Shor simulator."""

from __future__ import annotations

import argparse
import json
import random
import time
from dataclasses import asdict

from .core import ORDER_METHODS, factor_fast, generate_semiprime, multiplicative_order, rust_available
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
        default="auto",
        help="order-finding algorithm (default: auto — fastest available)",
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
        help="build a Shor quantum circuit from a Bitcoin private key or puzzle number",
    )
    circuit.add_argument(
        "--puzzle",
        type=int,
        default=None,
        help="puzzle number (1-160) with a known private key",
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
        help="emit circuit manifest as JSON",
    )
    circuit.add_argument(
        "--list-known",
        action="store_true",
        help="list all known puzzle private keys and exit",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "quantum":
        est = estimate_quantum_resources(args.bits)
        _print_quantum(est)
        return 0

    if args.command == "circuit":
        return _circuit(args)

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

    if args.key:
        private_key = int(args.key, 16)
    elif args.puzzle is not None:
        target = get_key_target(args.puzzle)
        if target is None:
            print(f"puzzle #{args.puzzle} has no known private key in puzzle_targets.csv")
            return 1
        private_key = target.private_key
    else:
        print("specify --puzzle N or --key <hex>")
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
            file=__import__("sys").stderr,
        )

    if args.json:
        print(manifest_json(circuit))
    else:
        _print_circuit(circuit)

    if args.openqasm:
        export_openqasm_file(circuit, args.openqasm)
        print(f"\nOpenQASM written to {args.openqasm}")

    return 0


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
