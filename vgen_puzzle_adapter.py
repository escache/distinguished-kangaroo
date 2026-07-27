#!/usr/bin/env python3
"""
Adapter that builds (and optionally runs) GPU vanity/puzzle-range commands
for `vgen` (Rust, wgpu), plus placeholders for `BitCrack`/`BitHacker`.

Usage:
  python3 vgen_puzzle_adapter.py --puzzle 135 --dry-run
  python3 vgen_puzzle_adapter.py --puzzle 135 --exec
  python3 vgen_puzzle_adapter.py --block1 --trailing-range --trailing-bits 66 --dry-run
  python3 vgen_puzzle_adapter.py --puzzle 66 --prefix "^1A" --exec

Install vgen:   cargo install vgen
Or BitCrack:    https://github.com/brichard19/BitCrack
"""

from __future__ import annotations

import argparse
import csv
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from kangaroo_solver.block1 import get_block1_target, trailing_bit_range
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles


def _puzzle_from_csv(n: int) -> dict | None:
    csv_path = Path(__file__).resolve().parent / "data" / "puzzle_targets.csv"
    with open(csv_path, newline="") as f:
        for row in csv.DictReader(f):
            if int(row["bits"]) == n:
                return row
    return None


def build_vgen_range_command(
    *,
    address: str,
    range_min: int,
    range_max: int,
    puzzle_n: int | None = None,
    prefix: str | None = None,
) -> list[str]:
    """Best-effort vgen `range` command.

    If `puzzle_n` is given, prefer the `boha:b1000:{n}` provider because it
    carries the exact target address and range.  Otherwise fall back to an
    explicit `--range` with a regex anchored on the address (or a vanity
    prefix if provided).
    """
    if prefix:
        pattern = prefix
    else:
        pattern = f"^{address}$"

    if puzzle_n is not None:
        # Exact-address provider built into vgen (boha puzzle library).
        return ["vgen", "range", "-p", f"boha:b1000:{puzzle_n}"]

    return [
        "vgen",
        "range",
        "-r",
        f"{range_min:x}:{range_max:x}",
        "-p",
        pattern,
    ]


def build_bitcrack_command(
    *,
    address: str,
    range_min: int,
    range_max: int,
    compressed: bool = True,
) -> list[str]:
    """BitCrack-style keyspace brute-force command."""
    cmd = [
        "cuBitCrack",
        "-i",
        "-",
        "--keyspace",
        f"{range_min:x}:{range_max:x}",
    ]
    if compressed:
        cmd.append("-c")
    # Address is fed on stdin or as an argument depending on the binary.
    return cmd


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--puzzle", type=int, help="Bitcoin puzzle number (e.g. 135)")
    ap.add_argument("--block1", action="store_true", help="Block 1 coinbase / Aranyn wallet key")
    ap.add_argument("--range-min", help="Hex range start (overrides puzzle/Block1)")
    ap.add_argument("--range-max", help="Hex range end (overrides puzzle/Block1)")
    ap.add_argument("--trailing-range", action="store_true", help="Use 138-bit trailing metadata as Block1 range center")
    ap.add_argument("--trailing-bits", type=int, default=66, help="Bit width for --trailing-range window")
    ap.add_argument("--prefix", help="Vanity address prefix regex for vgen (e.g. '^1Cat')")
    ap.add_argument("--vgen-path", default="vgen", help="Path to vgen binary")
    ap.add_argument("--format", default="p2pkh", choices=["p2pkh", "p2wpkh", "p2tr", "p2sh-p2wpkh", "ethereum"], help="Address format for vgen generate mode")
    ap.add_argument("--exec", action="store_true", help="Actually run the generated vgen command")
    ap.add_argument("--dry-run", action="store_true", help="Print command and exit (default when --exec is not set)")
    ap.add_argument("--output", "-o", type=Path, help="Write a shell script with the generated commands")
    args = ap.parse_args(argv)

    if args.puzzle and args.block1:
        print("--puzzle and --block1 are mutually exclusive", file=sys.stderr)
        return 1

    if args.puzzle:
        row = _puzzle_from_csv(args.puzzle)
        if row is None:
            print(f"puzzle #{args.puzzle} not found in puzzle_targets.csv", file=sys.stderr)
            return 1
        address = row["address"]
        range_min = int(row["range_min"], 16)
        range_max = int(row["range_max"], 16)
        puzzle_n = args.puzzle
    elif args.block1:
        if args.trailing_range:
            lo, hi = trailing_bit_range(args.trailing_bits)
        else:
            lo, hi = 1, 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364140
        target = get_block1_target(range_min=lo, range_max=hi)
        address = target.address
        range_min = target.range_min
        range_max = target.range_max
        puzzle_n = None
    else:
        if args.range_min is None or args.range_max is None:
            print("Specify --puzzle N, --block1, or both --range-min and --range-max", file=sys.stderr)
            return 1
        address = args.prefix or "ANY"
        range_min = int(args.range_min, 16)
        range_max = int(args.range_max, 16)
        puzzle_n = None

    # Override address with a vanity prefix if requested.
    if args.prefix:
        vgen_cmd = build_vgen_range_command(
            address=address,
            range_min=range_min,
            range_max=range_max,
            puzzle_n=puzzle_n,
            prefix=args.prefix,
        )
    else:
        vgen_cmd = build_vgen_range_command(
            address=address,
            range_min=range_min,
            range_max=range_max,
            puzzle_n=puzzle_n,
        )

    if args.prefix and not puzzle_n:
        # For pure vanity prefix, `vgen generate` is more natural, but it
        # does not accept a keyspace.  Stick to `vgen range` so the puzzle
        # range is respected.
        pass

    print("# vgen command (range scan)")
    print(shlex.join(vgen_cmd))

    if args.block1:
        print("\n# BitCrack command (keyspace brute force)")
        bc_cmd = build_bitcrack_command(
            address=address,
            range_min=range_min,
            range_max=range_max,
        )
        print(shlex.join(bc_cmd) + f" <<<'{address}'")

    if args.output:
        script = f"#!/bin/sh\n# Generated by vgen_puzzle_adapter.py\n\n"
        script += shlex.join(vgen_cmd) + "\n"
        if args.block1:
            script += f"printf '%s\\n' '{address}' | " + shlex.join(bc_cmd) + "\n"
        args.output.write_text(script)
        print(f"\nWrote {args.output}")

    if args.exec:
        vgen_bin = shutil.which(args.vgen_path) or args.vgen_path
        print(f"\nRunning: {shlex.join([vgen_bin, *vgen_cmd[1:]])}")
        return subprocess.run([vgen_bin, *vgen_cmd[1:]]).returncode

    if not args.dry_run and not args.exec:
        print("\nUse --exec to run the command, or --dry-run to suppress this message.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
