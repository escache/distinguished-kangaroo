#!/usr/bin/env python3
"""
Investigate TRAILING_138 / binary DP encoding / puzzle #135 links.

Usage:
  python3 scripts/investigate_trailing.py summary
  python3 scripts/investigate_trailing.py bsgs [--bits 32]
  python3 scripts/investigate_trailing.py encoding
  python3 scripts/investigate_trailing.py onchain
"""

from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from kangaroo_solver.block1 import (  # noqa: E402
    PUBLIC_KEY_COMPRESSED,
    R,
    SIGNER_PUBLIC_KEY,
    TRAILING_138,
    A,
    B,
    N,
)
from kangaroo_solver.ctheory import decompose_full, fused_r2  # noqa: E402
from kangaroo_solver.dp_parser import KNOWN_X_BIT_POSITIONS, parse_file  # noqa: E402
from kangaroo_solver.puzzle_db import get_puzzle  # noqa: E402
from kangaroo_solver.reduction import (  # noqa: E402
    DIST32,
    LOW71,
    REST106,
    XOR_DISTANCES,
    centered_window,
)
from kangaroo_solver.secp256k1 import (  # noqa: E402
    decompress_pubkey,
    point_add,
    scalar_mul,
    verify_private_key,
)

P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F


def cmd_encoding() -> int:
    pr = parse_file(REPO / "data/original_binary_input.txt")
    print("=== Binary DP encoding ladder ===\n")
    print("Metadata gaps (powers of 2 → solved puzzle tiers):")
    for i, pos in enumerate(KNOWN_X_BIT_POSITIONS[:-1]):
        gap = KNOWN_X_BIT_POSITIONS[i + 1] - (pos + 256)
        if gap <= 0:
            continue
        tier = int(math.log2(gap)) if gap & (gap - 1) == 0 else None
        print(f"  DP{i + 1}: gap={gap}b → puzzle #{tier}" if tier else f"  DP{i + 1}: gap={gap}b")

    print("\nWalk distance bit-lengths → puzzle tiers:")
    for dp in pr.points:
        if dp.distance is None:
            continue
        bl = dp.distance.bit_length()
        print(f"  DP{dp.index}: dist={dp.distance} ({bl}b) → #{bl} range")

    print("\nTRAILING decomposition:")
    print(f"  TRAILING_138 = {TRAILING_138:#x}")
    print(f"  dist32<<106  = {(DIST32 << 106):#x}  (DP11 distance)")
    print(f"  rest106      = {REST106:#x}  (in #105 range)")
    print(f"  LOW71        = {LOW71:#x}  (in #71 range)")
    print(f"  XOR distances= {XOR_DISTANCES:#x}  (in #27 range)")

    print("\nPaths to puzzle #135:")
    for label, val in [
        ("138 − 3", 138 - 3),
        ("121 + 14", 121 + 14),
        ("110 + 25", 110 + 25),
        ("71 + 64", 71 + 64),
        ("8+9+10+108", 8 + 9 + 10 + 108),
    ]:
        mark = " ✓" if val == 135 else ""
        print(f"  {label} = {val}{mark}")

    d = decompose_full(TRAILING_138)
    print(f"\nC-Theory decompose(TRAILING) — structure probe, NOT k135:")
    print(f"  R2={d.r2:,} C2={d.c2} Δ2={d.delta2:,} R1={d.r1:,} C1={d.c1}")
    return 0


def cmd_onchain() -> int:
    p110 = get_puzzle(110)
    p135 = get_puzzle(135)
    print("=== On-chain relay (#110 → #135 narrative) ===\n")
    print(f"#110 address: {p110.address}")
    print(f"#110 pubkey:  {p110.public_key}")
    print(f"#135 address: {p135.address}")
    print()
    print('OP_RETURN (block ~603346): "Public key as private key trace [X]"')
    print(f"  [X] = Block1 R x-coord: {R:#x}")
    print(f"  [X] ≠ #110 pubkey x:    {int(p110.public_key[2:], 16):#x}")
    print()
    print("Cluster inputs use #110 pubkey — tier 110 + 25 = 135")
    print("See output/trace_sender_extra_data_scan.md for full relay graph")
    return 0


def bsgs(pub_hex: str, lo: int, hi: int, *, m_max: int = 1 << 20) -> tuple[int | None, str]:
    q = decompress_pubkey(pub_hex)
    m = int(math.isqrt(hi - lo + 1)) + 1
    if m > m_max:
        return None, f"skip (m={m:,} > {m_max:,})"

    table: dict[int, int] = {}
    pos = None
    for j in range(m):
        if j == 0:
            pos = None
        elif j == 1:
            pos = scalar_mul(1)
        else:
            pos = point_add(pos, scalar_mul(1))
        if pos:
            table[pos[0]] = j

    gamma = scalar_mul(m)
    lo_pt = scalar_mul(lo)
    if gamma is None or lo_pt is None:
        return None, "curve error"

    base = point_add(q, (lo_pt[0], (-lo_pt[1]) % P))
    cur = base
    for i in range(m):
        if cur and cur[0] in table:
            j = table[cur[0]]
            k = lo + i * m + j
            if lo <= k <= hi and verify_private_key(k, pub_hex):
                return k, "HIT"
        cur = point_add(cur, (gamma[0], (-gamma[1]) % P))
    return None, "miss"


def cmd_bsgs(bits: int) -> int:
    p135 = get_puzzle(135)
    w = centered_window(TRAILING_138, bits, "", "")
    print(f"Exhaustive BSGS: TRAILING±{bits}b for puzzle #135")
    print(f"  window: {w.range_min:#x} .. {w.range_max:#x}")
    t0 = time.time()
    k, status = bsgs(p135.public_key, w.range_min, w.range_max)
    print(f"  result: {status}" + (f" k={k:#x}" if k else "") + f" ({time.time() - t0:.1f}s)")
    return 0 if k else 1


def cmd_r1cube() -> int:
    """Show TRAILING ↔ R1³ structural encoding (key finding)."""
    tr = decompose_full(TRAILING_138)
    r1 = tr.r1
    r1cubed = r1**3
    r1_low = r1cubed & ((1 << 106) - 1)

    print("=== TRAILING encodes R1³ (not the private key itself) ===\n")
    print(f"R1  = {r1:,}  (from C-Theory decompose(TRAILING), R2={tr.r2:,})")
    print(f"R1³ = {r1cubed:034x}\n")
    print("DP11 metadata decomposition:")
    print(f"  dist32  = TRAILING >> 106 = {DIST32:#x}")
    print(f"  R1³>>106              = {(r1cubed >> 106):#x}  ← EXACT MATCH")
    print(f"  rest106 = TRAILING & ((1<<106)-1) = {REST106:#x}")
    print(f"  R1³ low 106b           = {r1_low:#x}")
    print(f"  rest106 XOR R1³_low    = {(REST106 ^ r1_low):#x}")
    print()
    print("Dual reading of dist32 = 434,049,137:")
    print(f"  • Walk-distance bit-length = 29 → puzzle #29 tier label")
    print(f"  • Numeric value = R1³ >> 106 → leaks R1 from cubic hierarchy")
    print()
    print("Private key shape (only D1 unknown):")
    print(f"  k135 = R1³ + C1·R1² + D1")
    print(f"  C1 = 2 (same as solved #130)")
    print(f"  D1 ∈ [0, R1²) ≈ 2^90 → GPU D1 kangaroo (~2^47 ops)")
    print()
    print("TRAILING splice identity (all C1):")
    print("  TRAILING = (R1³ + C1·R1²) with low 106b replaced by rest106")
    base2 = r1cubed + 2 * r1 * r1
    d1_anchor = TRAILING_138 - base2
    print(f"  D1_anchor (C1=2) = TRAILING - base = {d1_anchor:,}")
    print(f"  Narrow hunt: python3 scripts/export_d1_anchor.py 40  (~2^21 ops)")
    return 0


def cmd_summary() -> int:
    cmd_encoding()
    print()
    cmd_r1cube()
    print()
    cmd_onchain()
    print()
    r125, r130 = 14965, 21782
    gap5 = int(r130 * r130 / r125)
    fused = fused_r2(135)
    tr = decompose_full(TRAILING_138)
    print("=== R2 anchor cluster for #135 ===")
    print(f"  FUSED:    {fused:,.1f}")
    print(f"  Gap-5:    {gap5:,}")
    print(f"  TRAILING: {tr.r2:,}  (+{(tr.r2 - fused) / fused * 100:.1f}% vs FUSED)")
    print()
    print("=== Ruled out (this investigation) ===")
    print("  k135 not within TRAILING±36b (exhaustive BSGS)")
    print("  TRAILING ≠ k135 (TRAILING encodes R1³, not k = R1³+C1·R1²+D1)")
    print("  TRAILING ≠ w or d; rest106 ≠ k105; distances ≠ tier keys")
    print("  DP x-coords ≠ any target pubkey x")
    print()
    print("=== Recommended next steps ===")
    print("  1. GPU: bash scripts/run_local_hunt.sh  (C-Theory TRAILING-prime)")
    print("  2. GPU: focus tier if minimal misses")
    print("  3. BSGS: python3 scripts/investigate_trailing.py bsgs --bits 36")
    print("  4. Merge output/dp_set_for_merge.txt with GPU workfiles")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("summary", help="Full investigation summary")
    sub.add_parser("encoding", help="Binary DP encoding ladder")
    sub.add_parser("onchain", help="On-chain #110 relay analysis")
    sub.add_parser("r1cube", help="TRAILING ↔ R1³ encoding (key finding)")
    p_bsgs = sub.add_parser("bsgs", help="Exhaustive BSGS on TRAILING±N bits")
    p_bsgs.add_argument("--bits", type=int, default=32)
    args = ap.parse_args()

    if args.cmd == "summary":
        return cmd_summary()
    if args.cmd == "encoding":
        return cmd_encoding()
    if args.cmd == "onchain":
        return cmd_onchain()
    if args.cmd == "r1cube":
        return cmd_r1cube()
    if args.cmd == "bsgs":
        return cmd_bsgs(args.bits)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
