#!/usr/bin/env python3
"""Export trailing-window kangaroo configs and run CPU hunts (Block 1, #135, signer)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from kangaroo_solver.block1 import (
    SIGNER_PUBLIC_KEY,
    get_block1_target,
    recover_signer_private_key,
    trailing_bit_range,
)
from kangaroo_solver.export import export_kangaroo_config
from kangaroo_solver.puzzle_db import get_puzzle, PuzzleTarget

OUT = Path("output/forward")
BITS = 66


def signer_target(bits: int = BITS) -> PuzzleTarget:
    lo, hi = trailing_bit_range(bits)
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


def export_all() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    lo, hi = trailing_bit_range(BITS)

    b1 = get_block1_target(range_min=lo, range_max=hi)
    export_kangaroo_config(b1, OUT / "block1_trailing66_kangaroo.txt")

    p135 = get_puzzle(135)
    assert p135 and p135.public_key
    p135_lo = max(lo, p135.range_min)
    p135_hi = min(hi, p135.range_max)
    export_kangaroo_config(
        PuzzleTarget(
            number=135,
            range_min=p135_lo,
            range_max=p135_hi,
            address=p135.address,
            hash160=p135.hash160,
            public_key=p135.public_key,
            private_key="",
            solved=False,
        ),
        OUT / "puzzle135_trailing66_kangaroo.txt",
    )

    export_kangaroo_config(signer_target(), OUT / "signer_trailing66_kangaroo.txt")

    manifest = OUT / "manifest.txt"
    manifest.write_text(
        f"Trailing {BITS}-bit window centered on 0x677c41c5…\n\n"
        f"Block 1 R (w):\n  {OUT / 'block1_trailing66_kangaroo.txt'}\n"
        f"  RCKangaroo: ./rckangaroo -range {lo:#x} {hi:#x} -pub {b1.public_key}\n\n"
        f"Puzzle #135:\n  {OUT / 'puzzle135_trailing66_kangaroo.txt'}\n"
        f"  RCKangaroo: ./rckangaroo -range {p135_lo:#x} {p135_hi:#x} -pub {p135.public_key}\n\n"
        f"Signer P (d):\n  {OUT / 'signer_trailing66_kangaroo.txt'}\n"
        f"  RCKangaroo: ./rckangaroo -range {lo:#x} {hi:#x} -pub {SIGNER_PUBLIC_KEY}\n\n"
        f"After w or d: recover partner via block1.recover_* helpers.\n"
    )
    print(manifest.read_text())


def run(cmd: list[str]) -> int:
    print(f"\n>>> {' '.join(cmd)}", flush=True)
    return subprocess.call(cmd)


def main() -> int:
    export_all()

    inp = "solver_data/original_binary_input.txt"
    run([sys.executable, "solve.py", "solve", inp, "--block1", "--trailing-range", "--trailing-bits", str(BITS)])
    run([sys.executable, "solve.py", "solve", inp, "--puzzle", "135"])

    def run_hunt(script: str, extra: list[str] | None = None) -> int:
        cmd = [sys.executable, script, "--full-trailing", "--trailing-only", "--max-bits", str(BITS)]
        if extra:
            cmd.extend(extra)
        return run(cmd)

    print("\n=== CPU trailing-only hunts (66-bit window) ===\n")
    rc = 0
    rc |= run_hunt("hunt_block1.py")
    rc |= run_hunt("hunt_puzzle135.py")
    rc |= run_hunt("hunt_signer.py")
    return min(rc, 1)


if __name__ == "__main__":
    raise SystemExit(main())
