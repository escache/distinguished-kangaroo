#!/usr/bin/env python3
"""
CTheory / Phase Solver — unified Bitcoin ECDLP solve pipeline.

Collision theory (CTheory):
  - Parse distinguished points from binary dumps or GPU workfiles
  - Classify tame vs wild herds
  - Detect same-x collisions and recover k = k1 + tame_dist - wild_dist

Phase solver:
  - Phase 1 (tame): build DP table over [range_min, range_max]
  - Phase 2 (wild): walk from target pubkey Q, collide against tame table
  - Phases can run on separate GPUs (tame on GPU A, wild on GPU B)

Reduction:
  - Rank search windows from trailing metadata, Block 1 linear binding, puzzle ranges
  - Export JeanLucPons / RCKangaroo configs and RunPod deployment manifests

Usage:
  python3 ctheory_phase_solver.py plan
  python3 ctheory_phase_solver.py merge solver_data/original_binary_input.txt --puzzle 135
  python3 ctheory_phase_solver.py tame --block1 --trailing-range -o output/tame.json
  python3 ctheory_phase_solver.py wild --puzzle 135 --tame output/tame.json
  python3 ctheory_phase_solver.py solve --puzzle 135 --trailing-range
  python3 ctheory_phase_solver.py export-runpod --puzzle 135
  python3 ctheory_phase_solver.py run --block1
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from kangaroo_solver.block1 import (
    PUBLIC_KEY_COMPRESSED,
    SIGNER_PUBLIC_KEY,
    get_block1_target,
    recover_signer_private_key,
    trailing_bit_range,
)
from kangaroo_solver.collision import (
    classify_point_for_puzzle,
    detect_collisions,
    find_verified_key_for_puzzle,
)
from kangaroo_solver.dp_parser import parse_file
from kangaroo_solver.export import export_dp_set, export_kangaroo_config, export_work_report
from kangaroo_solver.phase import (
    export_tame_table,
    load_tame_table,
    run_tame_phase,
    run_wild_phase,
    solve_two_phase,
)
from kangaroo_solver.puzzle_db import PuzzleTarget, get_puzzle, kangaroo_targets
from kangaroo_solver.reduction import candidate_windows, rank_windows, reduction_techniques
from kangaroo_solver.secp256k1 import verify_private_key


def _parse_hex(value: str) -> int:
    return int(value, 16) if value.lower().startswith("0x") else int(value, 16)


def resolve_target(args: argparse.Namespace) -> PuzzleTarget | None:
    if getattr(args, "block1", False):
        lo, hi = None, None
        if getattr(args, "trailing_range", False):
            lo, hi = trailing_bit_range(getattr(args, "trailing_bits", 66))
        if getattr(args, "range_min", None):
            lo = _parse_hex(args.range_min)
        if getattr(args, "range_max", None):
            hi = _parse_hex(args.range_max)
        return get_block1_target(range_min=lo, range_max=hi)
    if getattr(args, "puzzle", None) is not None:
        return get_puzzle(args.puzzle)
    if getattr(args, "signer", False):
        lo, hi = trailing_bit_range(getattr(args, "trailing_bits", 66))
        return PuzzleTarget(
            number=0,
            range_min=lo,
            range_max=hi,
            address="1HkWjBS5vPkCTgdJAJZJd4y4AY1mY6oE2E",
            hash160="",
            public_key=SIGNER_PUBLIC_KEY,
            private_key="",
            solved=False,
        )
    return None


def add_target_flags(parser: argparse.ArgumentParser, *, require_one: bool = False) -> None:
    g = parser.add_mutually_exclusive_group(required=require_one)
    g.add_argument("--puzzle", type=int, help="Bitcoin puzzle number (e.g. 71, 135)")
    g.add_argument("--block1", action="store_true", help="Block 1 coinbase ECDLP (Aranyn w)")
    g.add_argument("--signer", action="store_true", help="Aranyn signer d in trailing window")
    parser.add_argument("--range-min", help="Hex range start (--block1)")
    parser.add_argument("--range-max", help="Hex range end (--block1)")
    parser.add_argument("--trailing-range", action="store_true", help="66-bit trailing metadata window")
    parser.add_argument("--trailing-bits", type=int, default=66)


def cmd_plan(_args: argparse.Namespace) -> int:
    """Rank reduction windows and list implemented techniques."""
    windows = rank_windows(candidate_windows())
    techniques = reduction_techniques()

    print("=== CTheory / Phase Solver — Reduction Plan ===\n")
    print("Top search windows (lower bits = cheaper kangaroo):\n")
    for row in windows[:12]:
        print(
            f"  {row['label']:28s}  ~2^{row['bits']:.1f}  "
            f"ops≈{row['ops_2sqrt']}  dp_bits={row['dp_bits']}"
        )
        if row.get("puzzle135", {}).get("overlaps"):
            print(f"    └ overlaps puzzle #135 ({row['puzzle135']['overlap_bits']} bits)")
        if row.get("puzzle71", {}).get("overlaps"):
            print(f"    └ overlaps puzzle #71 ({row['puzzle71']['overlap_bits']} bits)")

    print("\nReduction techniques:\n")
    for t in techniques:
        print(f"  [{t['status']:18s}] {t['technique']}")
        print(f"    space: {t['space_factor']}  speed: {t['speed_factor']}")

    eligible = [p for p in kangaroo_targets() if p.number in (71, 105, 135)]
    print(f"\nKangaroo-eligible focus targets: {len(eligible)}")
    for p in eligible:
        print(f"  #{p.number:3d}  {p.address}  2^{p.bits}")

    print("\nRecommended pipeline:")
    print("  1. merge existing DPs (collision theory)")
    print("  2. CPU phase solve on trailing-66 window (solve --trailing-range)")
    print("  3. GPU export (export-runpod) → RCKangaroo / theCollider pool")
    print("  4. Re-merge GPU tame + wild workfiles (merge)")
    return 0


def cmd_merge(args: argparse.Namespace) -> int:
    """Collision theory: parse DPs, classify, detect collisions, recover key."""
    target = resolve_target(args)
    if not target:
        print("Specify --puzzle N, --block1, or --signer", file=sys.stderr)
        return 1
    if not target.public_key:
        print("Target has no public key for kangaroo", file=sys.stderr)
        return 1

    result = parse_file(args.input)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    export_work_report(result, out / "parse_report.txt")
    export_dp_set(result.points, out / "dp_set.txt")

    label = "block1" if args.block1 else f"puzzle_{target.number}" if args.puzzle else "signer"
    print(f"=== CTheory merge: {label} ===")
    print(f"  DPs parsed: {len(result.points)}")
    print(f"  Range: {target.range_min:#x} .. {target.range_max:#x}")
    print(f"  Pubkey: {target.public_key[:20]}…")

    collisions = detect_collisions(result.points)
    print(f"  Labeled collisions: {len(collisions)}")

    classified = [classify_point_for_puzzle(p, target) for p in result.points]
    tame_n = sum(1 for c in classified if c.herd == "tame")
    wild_n = sum(1 for c in classified if c.herd == "wild")
    print(f"  Classified: {tame_n} tame, {wild_n} wild, {len(classified) - tame_n - wild_n} unknown")

    solution = find_verified_key_for_puzzle(result.points, target)
    if solution and solution.verified:
        print(f"\n*** SOLVED {label} ***")
        print(f"  Private key: {solution.private_key_hex}")
        (out / f"solution_{label}.txt").write_text(
            f"target={label}\nprivate_key={solution.private_key_hex}\n"
            f"pubkey={solution.pubkey}\n"
        )
        if args.block1:
            d = recover_signer_private_key(solution.private_key)
            print(f"  Signer d:    {d:064x}")
            (out / f"solution_{label}.txt").write_text(
                (out / f"solution_{label}.txt").read_text()
                + f"signer_private_key={d:064x}\n"
            )
        return 0

    print("\nNo verified collision in parsed DPs.")
    print("Next: run GPU kangaroo (export-runpod), merge tame/wild workfiles, re-run merge.")
    export_kangaroo_config(target, out / f"{label}_kangaroo.txt")
    export_dp_set(result.points, out / "dp_set_for_merge.txt")
    return 1


def cmd_tame(args: argparse.Namespace) -> int:
    """Phase 1 only: build tame distinguished-point table."""
    target = resolve_target(args)
    if not target:
        print("Specify --puzzle, --block1, or --signer", file=sys.stderr)
        return 1

    print(f"=== Tame phase: {target.range_min:#x} .. {target.range_max:#x} ===")
    t0 = time.time()
    tame = run_tame_phase(
        target.range_min,
        target.range_max,
        dp_bits=args.dp_bits,
        tame_kangaroos=args.kangaroos,
        tame_steps=args.tame_steps,
        seed=args.seed,
    )
    elapsed = time.time() - t0
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    export_tame_table(tame, out)

    print(f"  DP bits:     {tame.dp_bits}")
    print(f"  Kangaroos:   {tame.kangaroos} × {tame.steps_per_kangaroo:,} steps")
    print(f"  DPs stored:  {tame.dp_count:,}")
    print(f"  Elapsed:     {elapsed:.1f}s")
    print(f"  Exported:    {out}")
    print("\nRun wild phase on same or different GPU:")
    print(f"  python3 ctheory_phase_solver.py wild --tame {out} ...")
    return 0


def cmd_wild(args: argparse.Namespace) -> int:
    """Phase 2 only: wild walk against existing tame table."""
    target = resolve_target(args)
    if not target or not target.public_key:
        print("Specify target with public key", file=sys.stderr)
        return 1

    tame = load_tame_table(args.tame)
    print(f"=== Wild phase against {args.tame} ===")
    print(f"  Tame DPs:    {tame.dp_count:,}")
    print(f"  Target Q:    {target.public_key[:20]}…")

    t0 = time.time()
    wild = run_wild_phase(
        target.public_key,
        target.range_min,
        target.range_max,
        tame,
        max_wild_steps=args.wild_steps,
        seed=args.seed,
    )
    elapsed = time.time() - t0

    print(f"  Wild hops:   {wild.wild_hops:,}")
    print(f"  DP checks:   {wild.tame_hits_checked:,}")
    print(f"  Collisions:  {wild.collisions_tested}")
    print(f"  Elapsed:     {elapsed:.1f}s")

    if wild.private_key is not None and verify_private_key(wild.private_key, target.public_key):
        print(f"\n*** SOLVED ***")
        print(f"  k = {wild.private_key:#x}")
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(f"private_key={wild.private_key:064x}\n")
        return 0

    print("\nNo collision in wild phase budget.")
    return 1


def cmd_solve(args: argparse.Namespace) -> int:
    """Full two-phase CPU kangaroo on target range."""
    target = resolve_target(args)
    if not target or not target.public_key:
        print("Specify kangaroo-eligible target", file=sys.stderr)
        return 1

    label = "block1" if args.block1 else f"puzzle #{target.number}"
    print(f"=== Two-phase solve: {label} ===")
    print(f"  Range: {target.range_min:#x} .. {target.range_max:#x}")
    width = target.range_max - target.range_min + 1
    print(f"  Width: ~2^{width.bit_length() - 1}")

    t0 = time.time()
    result = solve_two_phase(
        target.public_key,
        target.range_min,
        target.range_max,
        dp_bits=args.dp_bits,
        max_wild_steps=args.wild_steps,
        tame_kangaroos=args.kangaroos,
        tame_steps=args.tame_steps,
        seed=args.seed,
    )
    elapsed = time.time() - t0

    if result and result.verified:
        print(f"\n*** SOLVED in {elapsed:.1f}s ***")
        print(f"  k = {result.private_key:#x}")
        print(f"  Tame DPs: {result.tame.dp_count:,}")
        print(f"  Wild hops: {result.wild.wild_hops:,}")
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            f"private_key={result.private_key:064x}\n"
            f"range_min={result.range_min:x}\n"
            f"range_max={result.range_max:x}\n"
            f"pubkey={result.pubkey}\n"
        )
        if args.block1:
            d = recover_signer_private_key(result.private_key)
            print(f"  Signer d = {d:#x}")
        return 0

    print(f"\nNo key found ({elapsed:.1f}s).")
    print("Export GPU config: python3 ctheory_phase_solver.py export-runpod ...")
    return 1


def cmd_export_runpod(args: argparse.Namespace) -> int:
    """Export kangaroo config + RunPod pod template overrides."""
    target = resolve_target(args)
    if not target or not target.public_key:
        if args.puzzle is None and not args.block1:
            args.puzzle = 135
            target = get_puzzle(135)
        if not target or not target.public_key:
            print("No kangaroo-eligible target", file=sys.stderr)
            return 1

    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)
    label = "block1" if args.block1 else f"puzzle{target.number}"
    kangaroo_path = out_dir / f"{label}_kangaroo.txt"
    export_kangaroo_config(target, kangaroo_path)

    gpu = args.gpu.upper()
    if gpu.startswith("MI300") or gpu.startswith("AMD"):
        image = "rocm/dev-ubuntu-22.04"
        solver = "BtcMole"
        start_cmd = (
            f"cd /workspace && bm078 bf -pz {target.number} +amdgpu"
            if target.number and not args.block1
            else "cd /workspace && ./rckangaroo-rocm -pub " + target.public_key
        )
        notes = "AMD MI300X requires ROCm image, not CUDA PyTorch."
    else:
        image = "runpod/pytorch:1.0.2-cu1281-torch280-ubuntu2404"
        solver = "RCKangaroo / theCollider"
        start_cmd = (
            f"cd /workspace && ./rckangaroo -range {target.range_min:#x} "
            f"{target.range_max:#x} -pub {target.public_key}"
        )
        notes = "NVIDIA GPU: use CUDA solvers (RCKangaroo, theCollider pool)."

    manifest = {
        "target": label,
        "range_min": f"{target.range_min:x}",
        "range_max": f"{target.range_max:x}",
        "public_key": target.public_key,
        "address": target.address,
        "runpod": {
            "gpu": gpu,
            "gpu_count": 1,
            "container_image": image,
            "container_disk_gb": 50,
            "volume_disk_gb": 150,
            "volume_mount": "/workspace",
            "expose_tcp_ports": [22],
            "expose_http_ports": [],
            "container_start_command": start_cmd,
            "notes": notes,
        },
        "phase_strategy": {
            "phase_1_tame": "GPU A or first half of runtime — build tame DP table",
            "phase_2_wild": "GPU B or second half — wild walk from Q, merge DPs",
            "merge": f"python3 ctheory_phase_solver.py merge solver_data/original_binary_input.txt --puzzle {target.number}" if target.number else f"python3 ctheory_phase_solver.py merge solver_data/original_binary_input.txt --block1",
        },
        "kangaroo_config": str(kangaroo_path),
        "solver_recommendation": solver,
    }

    manifest_path = out_dir / f"{label}_runpod.json"
    manifest_path.write_text(json.dumps(manifest, indent=2))

    print(f"=== RunPod export: {label} ===\n")
    print(f"Kangaroo config: {kangaroo_path}")
    print(f"RunPod manifest: {manifest_path}\n")
    print("Pod template overrides:")
    rp = manifest["runpod"]
    print(f"  GPU:           {rp['gpu']}")
    print(f"  Image:         {rp['container_image']}")
    print(f"  Container disk:{rp['container_disk_gb']} GB")
    print(f"  Volume:        {rp['volume_disk_gb']} GB → {rp['volume_mount']}")
    print(f"  TCP ports:     {rp['expose_tcp_ports']}")
    print(f"  Start command: {rp['container_start_command']}")
    print(f"\n  Note: {rp['notes']}")
    print("\nPhase split (2-GPU):")
    print("  1. Tame phase on GPU 0 → export workfile")
    print("  2. Wild phase on GPU 1 → export workfile")
    print("  3. merge workfiles via ctheory_phase_solver.py merge")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    """Full pipeline: plan → merge DPs → CPU solve → export."""
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)

    print("Step 1/4: Reduction plan")
    cmd_plan(args)

    inp = Path(args.input)
    if inp.exists():
        print(f"\nStep 2/4: Collision theory merge ({inp})")
        rc_merge = cmd_merge(args)
    else:
        print(f"\nStep 2/4: Skip merge (no {inp})")
        rc_merge = 1

    if rc_merge == 0:
        return 0

    print("\nStep 3/4: Two-phase CPU kangaroo")
    rc_solve = cmd_solve(args)
    if rc_solve == 0:
        return 0

    print("\nStep 4/4: Export GPU / RunPod config")
    cmd_export_runpod(args)
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description="CTheory / Phase Solver — collision theory + tame/wild kangaroo pipeline"
    )
    parser.add_argument("-o", "--output", default="output")
    sub = parser.add_subparsers(dest="command", required=True)

    p_plan = sub.add_parser("plan", help="Rank reduction windows and techniques")
    p_plan.set_defaults(func=cmd_plan)

    p_merge = sub.add_parser("merge", help="Collision theory DP merge and key recovery")
    p_merge.add_argument("input", type=Path, default=Path("solver_data/original_binary_input.txt"), nargs="?")
    add_target_flags(p_merge, require_one=True)
    p_merge.set_defaults(func=cmd_merge)

    p_tame = sub.add_parser("tame", help="Phase 1: build tame DP table")
    add_target_flags(p_tame, require_one=True)
    p_tame.add_argument("-o", "--output", default="output/tame_table.json")
    p_tame.add_argument("--dp-bits", type=int, default=None)
    p_tame.add_argument("--kangaroos", type=int, default=8)
    p_tame.add_argument("--tame-steps", type=int, default=None)
    p_tame.add_argument("--seed", type=int, default=0)
    p_tame.set_defaults(func=cmd_tame)

    p_wild = sub.add_parser("wild", help="Phase 2: wild walk against tame table")
    add_target_flags(p_wild, require_one=True)
    p_wild.add_argument("--tame", type=Path, required=True)
    p_wild.add_argument("-o", "--output", default="output/solution.txt")
    p_wild.add_argument("--wild-steps", type=int, default=50_000_000)
    p_wild.add_argument("--seed", type=int, default=1)
    p_wild.set_defaults(func=cmd_wild)

    p_solve = sub.add_parser("solve", help="Full two-phase CPU kangaroo")
    add_target_flags(p_solve, require_one=True)
    p_solve.add_argument("-o", "--output", default="output/solution.txt")
    p_solve.add_argument("--dp-bits", type=int, default=None)
    p_solve.add_argument("--kangaroos", type=int, default=8)
    p_solve.add_argument("--tame-steps", type=int, default=None)
    p_solve.add_argument("--wild-steps", type=int, default=50_000_000)
    p_solve.add_argument("--seed", type=int, default=0)
    p_solve.set_defaults(func=cmd_solve)

    p_exp = sub.add_parser("export-runpod", help="Export kangaroo + RunPod manifest")
    add_target_flags(p_exp)
    p_exp.add_argument("--gpu", default="RTX4090", help="RTX4090 | MI300X | A100")
    p_exp.set_defaults(puzzle=135, func=cmd_export_runpod)

    p_run = sub.add_parser("run", help="Full pipeline: plan → merge → solve → export")
    p_run.add_argument("input", type=Path, nargs="?", default=Path("solver_data/original_binary_input.txt"))
    add_target_flags(p_run, require_one=True)
    p_run.add_argument("--gpu", default="RTX4090")
    p_run.add_argument("--wild-steps", type=int, default=10_000_000)
    p_run.add_argument("--kangaroos", type=int, default=8)
    p_run.set_defaults(trailing_range=True, trailing_bits=66, func=cmd_run)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
