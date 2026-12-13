#!/usr/bin/env python3
"""Generic local C-Theory / interval-kangaroo hunt orchestrator."""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kangaroo_solver.ctheory import (  # noqa: E402
    decompose_full,
    d1_kangaroo_required_ops,
    fused_r2,
    kangaroo_ops,
    reconstruct_k,
)
from kangaroo_solver.kangaroo import pollard_kangaroo  # noqa: E402
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles  # noqa: E402
from kangaroo_solver.research import (  # noqa: E402
    enumerate_feasible_r2_lattice,
    strategic_delta2_hints,
)
from kangaroo_solver.secp256k1 import verify_private_key  # noqa: E402
from kangaroo_solver.wrapped_export import (  # noqa: E402
    build_anchor_slots,
    build_minimal_slots,
    build_narrow_slots,
)
from kangaroo_solver.wrapped_kangaroo import d1_kangaroo  # noqa: E402

GH_PER_GPU = 14e9
HINT_BUDGETS = (85, 5)
TIERS = ("anchor", "narrow", "minimal")
# Validated by scripts/loo_fused_compare.py after high-N baseline pruning:
# N≥120 MAE = 0.80%; use a 3× band with a 1.5% minimum guardrail.
WINDOW_SIGMAS = 3
LOO_MAE_HIGH_N = 0.0080
WINDOW_FLOOR = 0.015


def _bits(value: float) -> float:
    return math.log2(max(value, 1.0))


def _target_or_error(n: int):
    target = get_puzzle(n)
    if target is None:
        raise ValueError(f"puzzle #{n} is not in the database")
    if not target.public_key:
        raise ValueError(
            f"puzzle #{n} has no public key; local ECDLP hunting is unavailable "
            "(this is expected for puzzles such as #136–#139)"
        )
    return target


def _representative_d1(n: int, r2: int, target: Any) -> tuple[int, int]:
    hints = strategic_delta2_hints(
        r2, 0, target.range_min, target.range_max, n,
    )
    delta2 = hints[0] if hints else 0
    r1 = r2**3 + delta2
    return r1, d1_kangaroo_required_ops(r1)


def plan_puzzle(n: int) -> int:
    try:
        target = _target_or_error(n)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    fused = fused_r2(n)
    r2 = max(1, round(fused))
    lattice = enumerate_feasible_r2_lattice(n)
    old_window_r2 = [
        value for value in lattice
        if abs(value - fused) / max(fused, 1.0) <= 0.05
    ]
    window_band = max(WINDOW_FLOOR, WINDOW_SIGMAS * LOO_MAE_HIGH_N)
    window_r2 = [
        value for value in lattice
        if abs(value - fused) / max(fused, 1.0) <= window_band
    ]
    delta2_span = r2 * r2
    r1, d1_ops = _representative_d1(n, r2, target)
    plain_ops = kangaroo_ops(n - 1)
    plain_hours = plain_ops / (GH_PER_GPU * 3600)
    naive_ops_bits = _bits(len(lattice) * delta2_span * d1_ops)

    print(f"Puzzle #{n} hunt plan")
    print(f"  pubkey: present ({target.public_key})")
    print(f"  range: [{target.range_min:#x}, {target.range_max:#x}]")
    print(f"  FUSED R2: {fused:,.1f} (representative integer R2={r2:,})")
    print(f"  feasible R2 lattice: {len(lattice):,}")
    print(
        f"  ±5% feasible R2 window (legacy-width reference): "
        f"{len(old_window_r2):,} candidate R2 slots"
    )
    print(
        f"  ±{window_band * 100:.1f}% window "
        f"({WINDOW_SIGMAS}× validated N≥120 LOO MAE "
        f"{LOO_MAE_HIGH_N * 100:.2f}%, floor {WINDOW_FLOOR * 100:.1f}%): "
        f"{len(window_r2):,} candidate R2 slots"
    )
    print(
        f"  Δ2 span at representative R2: {delta2_span:,} "
        f"(2^{_bits(delta2_span):.2f})"
    )
    for hints in HINT_BUDGETS:
        fraction = hints / delta2_span
        print(
            f"  {hints} Δ2 hints: {fraction:.3e} of span; "
            f"about 1 in {1 / fraction:,.1f}; "
            f"P(hit | correct R2)={fraction:.3e}"
        )
    print(
        f"  plain interval kangaroo: 2^{_bits(plain_ops):.2f} ops; "
        f"{plain_hours:,.0f} GPU-hours at {GH_PER_GPU / 1e9:.0f}e9 ops/GPU-s "
        "(honest floor)"
    )
    print(
        f"  naive C-Theory Δ2 enumeration: approximately "
        f"2^{naive_ops_bits:.2f} ops "
        f"(lattice × R2² × representative D1 work; R1={r1:,})"
    )
    print(
        "  conclusion: C-Theory slots only win if the key has predicted "
        "low-complexity Δ2 structure, which solved keys do not show; "
        "this R2 band does not reduce the Δ2 wall."
    )
    return 0


def _tier_builder(n: int, tier: str) -> list[dict[str, Any]]:
    if tier == "anchor":
        return build_anchor_slots(n)
    if tier == "narrow":
        return build_narrow_slots(n)
    return build_minimal_slots(n)


def export_puzzle(n: int, tier: str, gpus: int, outdir: Path) -> int:
    try:
        _target_or_error(n)
        # Resolve the builder here so unsupported or empty tiers fail before
        # delegating the actual manifest/config contract to the existing exporter.
        _tier_builder(n, tier)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    command = [
        sys.executable,
        str(ROOT / "export_ctheory_gpu_d1.py"),
        "--puzzle",
        str(n),
        "--tier",
        tier,
        "--d1-preset",
        "high_n_minmax",
        "--gpus",
        str(gpus),
        "-o",
        str(outdir),
    ]
    try:
        subprocess.run(command, cwd=ROOT, check=True)
    except subprocess.CalledProcessError as exc:
        print(f"ERROR: exporter failed with exit code {exc.returncode}", file=sys.stderr)
        return exc.returncode or 1

    manifest_path = outdir / "manifest.json"
    if not manifest_path.exists():
        print(f"ERROR: exporter did not create {manifest_path}", file=sys.stderr)
        return 1
    manifest = json.loads(manifest_path.read_text())
    configs = manifest.get("configs") or []
    if not all({"id", "r1", "c1", "d1_lo", "d1_hi"} <= set(cfg) for cfg in configs):
        print("ERROR: manifest configs do not match recovery schema", file=sys.stderr)
        return 1
    print(f"Manifest verified: {manifest_path} ({len(configs)} configs)")
    return 0


def _default_solved(target_n: int | None) -> Any:
    if target_n is not None:
        target = get_puzzle(target_n)
        if target is None or not target.private_key or not target.public_key:
            raise ValueError(f"solved puzzle #{target_n} with a public key was not found")
        return target
    candidates = [
        p for p in load_puzzles()
        if p.private_key and p.public_key and 45 <= p.number <= 60
    ]
    if not candidates:
        candidates = [
            p for p in load_puzzles() if p.private_key and p.public_key
        ]
    if not candidates:
        raise ValueError("no solved puzzle with a public key is available")
    return min(candidates, key=lambda p: abs(p.number - 50))


def run_selftest(solved_n: int | None = None, radius: int = 8) -> bool:
    try:
        target = _default_solved(solved_n)
    except ValueError as exc:
        print(f"FAIL: {exc}")
        return False

    true_k = int(target.private_key, 16)
    decomposition = decompose_full(true_k)
    d1_lo = max(0, decomposition.d1 - radius)
    d1_hi = min(decomposition.r1 * decomposition.r1 - 1, decomposition.d1 + radius)
    d1_hit = d1_kangaroo(
        target.public_key,
        decomposition.r1,
        decomposition.c1,
        d1_lo,
        d1_hi,
        max_wild_steps=2_000,
        seed=0,
    )
    d1_ok = (
        d1_hit == true_k
        and d1_hit is not None
        and verify_private_key(d1_hit, target.public_key)
    )
    print(
        f"D1 selftest #{target.number}: "
        f"{'PASS' if d1_ok else 'FAIL'} "
        f"(window=[{d1_lo}, {d1_hi}])"
    )

    key_lo = max(target.range_min, true_k - radius)
    key_hi = min(target.range_max, true_k + radius)
    plain_result = pollard_kangaroo(
        target.public_key, key_lo, key_hi, max_wild_steps=2_000, seed=0,
    )
    plain_hit = plain_result.private_key if plain_result is not None else None
    plain_ok = (
        plain_hit == true_k
        and plain_hit is not None
        and verify_private_key(plain_hit, target.public_key)
    )
    print(
        f"plain interval selftest #{target.number}: "
        f"{'PASS' if plain_ok else 'FAIL'} "
        f"(window=[{key_lo}, {key_hi}])"
    )
    return d1_ok and plain_ok


def run_slot(slot_index: int, manifest_path: Path, max_steps: int | None) -> int:
    try:
        manifest = json.loads(manifest_path.read_text())
        configs = manifest.get("configs") or []
        if slot_index < 0 or slot_index >= len(configs):
            raise ValueError(f"slot index {slot_index} outside 0..{len(configs) - 1}")
        config = configs[slot_index]
        n = int(manifest["puzzle"])
        target = _target_or_error(n)
        required = {"r1", "c1", "d1_lo", "d1_hi"}
        if not required <= set(config):
            raise ValueError("manifest config lacks r1/c1/d1_lo/d1_hi")
    except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    hit = d1_kangaroo(
        target.public_key,
        int(config["r1"]),
        int(config["c1"]),
        int(config["d1_lo"]),
        int(config["d1_hi"]),
        max_wild_steps=max_steps,
        seed=int(config.get("id", slot_index)),
    )
    if hit is None:
        print(f"No hit for slot {slot_index} within the supplied budget.")
        return 0
    ok = verify_private_key(hit, target.public_key)
    print(f"slot {slot_index}: k={hit:#x} verify={'PASS' if ok else 'FAIL'}")
    if not ok:
        return 1
    d1 = hit - (int(config["r1"]) ** 3 + int(config["c1"]) * int(config["r1"]) ** 2)
    out = ROOT / "output" / f"SOLVED_p{n}.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        f"puzzle={n}\nprivate_key={hit:064x}\naddress={target.address}\n"
        f"D1={d1}\nr1={int(config['r1'])}\nc1={int(config['c1'])}\n"
    )
    print(f"written → {out}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    plan = sub.add_parser("plan", help="Print an honest local/GPU search plan")
    plan.add_argument("--puzzle", type=int, default=140)

    export = sub.add_parser("export", help="Export runnable D1 configs and manifest")
    export.add_argument("--puzzle", type=int, default=140)
    export.add_argument("--tier", choices=TIERS, default="narrow")
    export.add_argument("--gpus", type=int, default=4)
    export.add_argument("--outdir", type=Path, required=True)

    selftest = sub.add_parser("selftest", help="Run local D1 and plain-kangaroo proofs")
    selftest.add_argument("--solved-n", type=int, default=None)

    run = sub.add_parser("run", help="Run one manifest slot locally")
    run.add_argument("--slot", type=int, required=True)
    run.add_argument("--manifest", type=Path, required=True)
    run.add_argument("--max-steps", type=int, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    commands = set(("plan", "export", "selftest", "run"))
    if not args:
        args = ["plan"]
    elif args[0] not in commands and args[0] not in ("-h", "--help"):
        args.insert(0, "plan")
    parser = build_parser()
    parsed = parser.parse_args(args)
    if parsed.command == "plan":
        return plan_puzzle(parsed.puzzle)
    if parsed.command == "export":
        if parsed.gpus < 1:
            parser.error("--gpus must be positive")
        return export_puzzle(parsed.puzzle, parsed.tier, parsed.gpus, parsed.outdir)
    if parsed.command == "selftest":
        return 0 if run_selftest(parsed.solved_n) else 1
    return run_slot(parsed.slot, parsed.manifest, parsed.max_steps)


if __name__ == "__main__":
    raise SystemExit(main())
