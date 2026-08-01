#!/usr/bin/env python3
"""Export narrow D1-anchor GPU config around TRAILING splice point."""

from __future__ import annotations

import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from kangaroo_solver.block1 import TRAILING_138  # noqa: E402
from kangaroo_solver.ctheory import phase3_q_from_r1  # noqa: E402
from kangaroo_solver.puzzle_db import get_puzzle  # noqa: E402

R2, C2, D2 = 32003, 0, 55703163
R1 = R2**3 + C2 * R2**2 + D2
C1 = 2
BASE = R1**3 + C1 * R1 * R1
D1_ANCHOR = TRAILING_138 - BASE
R1_SQ = R1 * R1


def export(bits: int = 40, out: Path | None = None) -> Path:
    half = 1 << (bits - 1)
    lo = max(0, D1_ANCHOR - half)
    hi = min(R1_SQ - 1, D1_ANCHOR + half - 1)
    p135 = get_puzzle(135)
    q = phase3_q_from_r1(p135.public_key, R1, C1)

    out = out or Path("output/ctheory_gpu_d1_anchor")
    out.mkdir(parents=True, exist_ok=True)
    cfg = out / f"p135_d1_anchor_pm{bits}b.txt"
    cfg.write_text(f"{lo:x}\n{hi:x}\n{q}\n")

    width = hi - lo + 1
    ops = 2.08 * math.sqrt(width)
    print(f"Exported D1-anchor config → {cfg}")
    print(f"  D1 anchor = {D1_ANCHOR:,}  (TRAILING - base(C1=2))")
    print(f"  window    = ±{bits}b  [{lo:#x}, {hi:#x}]")
    print(f"  ops       ≈ 2^{math.log2(ops):.1f}")
    print(f"  Q         = {q}")
    return cfg


if __name__ == "__main__":
    bits = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    export(bits)
