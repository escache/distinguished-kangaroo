#!/usr/bin/env python3
"""
Continue C-Theory decomposition — 5-level cubic hierarchy.

  k  = R1³ + C1·R1² + D1
  R1 = R2³ + C2·R2² + Δ2
  R2 = S3³ + γ3·S3² + δ3
  S3 = S4³ + γ4·S4² + δ4
  S4 = S5³ + γ5·S5² + δ5

Examples:
  python3 decompose.py key 0x677c41c59a37363851bba21a2db1a8eb95   # TRAILING_138
  python3 decompose.py tier 135                                     # anchors + frontier
  python3 decompose.py bands 135                                    # γ3 search bands
  python3 decompose.py branch --r2 32003 --c2 0 --delta2 55703163 --c1 2
"""

from __future__ import annotations

import argparse
import math
import sys

from kangaroo_solver.ctheory import (
    TRAILING_138,
    d1_kangaroo_budget_for_slot,
    decompose_full,
    decompose_level1,
    decompose_level2,
    decompose_level3,
    decompose_level4,
    decompose_level5,
    fused_r2,
    kangaroo_ops,
    phase3_q_from_r1,
    puzzle_bounded_d1,
    reconstruct_k,
    s3_deterministic,
    s4_deterministic,
    s5_deterministic,
)
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.research import (
    sequence_g3_bands,
    sequence_g4_bands,
    sequence_g5_for_s4,
    sequence_r2_gap5_predict,
    trailing_full_chain,
)
from kangaroo_solver.secp256k1 import compress_pubkey, scalar_mul, verify_private_key


def _fmt(n: int) -> str:
    return f"{n:,}"


def cmd_key(k: int) -> int:
    d = decompose_full(k)
    ok = reconstruct_k(d.r1, d.c1, d.d1) == k
    pub = compress_pubkey(scalar_mul(k))

    print("=" * 72)
    print(f"k = {k:#x}  ({k.bit_length()} bits)  round-trip={'OK' if ok else 'FAIL'}")
    print(f"pub = {pub}")
    print()
    print("Level 1  k  = R1³ + C1·R1² + D1")
    print(f"         R1={_fmt(d.r1)}  C1={d.c1}  D1={_fmt(d.d1)}")
    print("Level 2  R1 = R2³ + C2·R2² + Δ2")
    print(f"         R2={_fmt(d.r2)}  C2={d.c2}  Δ2={_fmt(d.delta2)}")
    print("Level 3  R2 = S3³ + γ3·S3² + δ3")
    print(f"         S3={d.s3}  γ3={d.g3}  δ3={_fmt(d.delta3)}")
    print("Level 4  S3 = S4³ + γ4·S4² + δ4")
    print(f"         S4={d.s4}  γ4={d.g4}  δ4={d.delta4}")
    print("Level 5  S4 = S5³ + γ5·S5² + δ5")
    print(f"         S5={d.s5}  γ5={d.g5}  δ5={d.delta5}")
    return 0 if ok else 1


def cmd_tier(n: int, *, include_trailing: bool = True) -> int:
    s5 = s5_deterministic(n)
    s4 = s4_deterministic(n)
    s3 = s3_deterministic(n)
    g5 = sequence_g5_for_s4(n)
    g4s = sequence_g4_bands(n)
    g3s = sequence_g3_bands(n)
    gap = sequence_r2_gap5_predict(n)

    print("=" * 72)
    print(f"PUZZLE #{n} — decomposition frontier")
    print("=" * 72)
    print()
    print("Deterministic (no search):")
    print(f"  S5 = floor(2^((N-1)/243)) = {s5}")
    print(f"  S4 = floor(2^((N-1)/81))  = {s4}")
    print(f"  S3 = floor(2^((N-1)/27))  = {s3}")
    print(f"  γ5 = {g5}  (S4 − S5³ when S5={s5})")
    if n >= 130:
        print(f"  γ4 = 0, δ4 = 4  (only valid band when S4={s4}, S3={s3})")
    print()
    print("Next level to enumerate:")
    print(f"  γ3 bands (priority order): {g3s}")
    s3_sq = s3 * s3
    for g3 in g3s[:4]:
        lo = s3**3 + g3 * s3_sq
        hi = lo + s3_sq - 1
        print(f"    γ3={g3}: R2 ∈ [{_fmt(lo)}, {_fmt(hi)}]  ({s3_sq:,} values)")
    print()
    print("R2 hypotheses:")
    print(f"  FUSED     ≈ {_fmt(int(fused_r2(n)))}")
    if gap:
        print(f"  gap-5     ≈ {_fmt(gap)}")
    if include_trailing and n == 135:
        chain = trailing_full_chain()
        print(f"  TRAILING  = {_fmt(chain['r2'])}  (γ3={chain['g3']} δ3={chain['delta3']:,})")
        print()
        print("TRAILING full chain:")
        print(
            f"  S5={chain['s5']} γ5={chain['g5']} → S4={chain['s4']} γ4={chain['g4']} δ4={chain['delta4']}"
            f" → S3={chain['s3']} γ3={chain['g3']} δ3={chain['delta3']:,}"
            f" → R2={_fmt(chain['r2'])} C2={chain['c2']} Δ2={_fmt(chain['delta2'])}"
            f" → R1={_fmt(chain['r1'])} C1={chain['c1']} D1={_fmt(chain['d1'])}"
        )
        tr_pub = compress_pubkey(scalar_mul(TRAILING_138))
        target = get_puzzle(135)
        if target and target.public_key:
            print()
            print(f"  TRAILING pubkey : {tr_pub}")
            print(f"  #135 target pub : {target.public_key}")
            print(f"  Match (NOT k135): {tr_pub == target.public_key}")
    elif n == 135:
        print("  TRAILING  : excluded (--no-trailing)")

    p = get_puzzle(n)
    if p and p.private_key:
        print()
        print("Known solution decomposition:")
        return cmd_key(int(p.private_key, 16))
    print()
    print("Below R2: enumerate C2∈{0,1,2}, Δ2∈[0,R2²), then C1∈{0,1,2}, D1∈[0,R1²) — GPU kangaroo on D1.")
    return 0


def cmd_bands(n: int, *, limit: int) -> int:
    s3 = s3_deterministic(n)
    s3_sq = s3 * s3
    g3s = sequence_g3_bands(n)
    print(f"S3={s3}  bands={g3s}  δ3 width={s3_sq:,} per γ3\n")
    print(f"{'γ3':>3}  {'R2 lo':>12}  {'R2 hi':>12}  {'width':>8}  sample R2")
    print("-" * 55)
    shown = 0
    for g3 in g3s:
        lo = s3**3 + g3 * s3_sq
        hi = lo + s3_sq - 1
        mid = lo + s3_sq // 2
        print(f"{g3:>3}  {lo:>12,}  {hi:>12,}  {s3_sq:>8,}  {mid:,}")
        shown += 1
        if shown >= limit:
            break
    print(f"\n… {len(g3s)} γ3 band(s) total; use analyze_ctheory_decompose.py for full report.")
    return 0


def cmd_branch(r2: int, c2: int, delta2: int, c1: int, *, puzzle: int) -> int:
    r1 = r2**3 + c2 * r2**2 + delta2
    base = r1**3 + c1 * r1 * r1
    s3, g3, d3 = decompose_level3(r2)
    s4, g4, d4 = decompose_level4(s3)
    s5, g5, d5 = decompose_level5(s4)

    target = get_puzzle(puzzle)
    if not target:
        print(f"puzzle #{puzzle} not found", file=sys.stderr)
        return 1
    lo, hi = target.range_min, target.range_max
    d1_lo, d1_hi = puzzle_bounded_d1(r1, c1, lo, hi)

    print("=" * 72)
    print(f"Branch puzzle #{puzzle}")
    print("=" * 72)
    print(f"R2={_fmt(r2)}  C2={c2}  Δ2={_fmt(delta2)}")
    print(f"  → R1={_fmt(r1)}  ({r1.bit_length()} bits)")
    print(f"R1={_fmt(r1)}  C1={c1}")
    print(f"  → k base = R1³ + C1·R1² = {base:#x}")
    print(f"  → D1 search [{_fmt(d1_lo)}, {_fmt(d1_hi)}]  ({max(0, d1_hi - d1_lo + 1):,} candidates)")
    print()
    print("Hierarchy check:")
    print(f"  S3={s3} γ3={g3} δ3={_fmt(d3)}")
    print(f"  S4={s4} γ4={g4} δ4={d4}")
    print(f"  S5={s5} γ5={g5} δ5={d5}")
    if target.public_key:
        q = phase3_q_from_r1(target.public_key, r1, c1)
        width = max(0, d1_hi - d1_lo + 1)
        _, _, steps = d1_kangaroo_budget_for_slot(r1, c1, lo, hi, for_gpu=False)
        print()
        print("Pubkey-known phase 3 (D1 kangaroo):")
        print(f"  target P     : {target.public_key}")
        print(f"  wild Q = P−base·G: {q}")
        print(f"  find D1 ∈ [{_fmt(d1_lo)}, {_fmt(d1_hi)}]  ({width.bit_length()} bits, ~{width:,} values)")
        print(f"  verify k=base+D1 with verify_private_key(k, P)")
        print(f"  kangaroo budget: ~2^{math.log2(kangaroo_ops(math.log2(width))):.1f} ops  ({steps:,} max steps)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_key = sub.add_parser("key", help="Full 5-level decomposition of a private key")
    p_key.add_argument("value", type=lambda x: int(x, 0))

    p_tier = sub.add_parser("tier", help="Show deterministic anchors + frontier for puzzle N")
    p_tier.add_argument("n", type=int)
    p_tier.add_argument("--no-trailing", action="store_true")

    p_bands = sub.add_parser("bands", help="List γ3 bands and R2 ranges for puzzle N")
    p_bands.add_argument("n", type=int)
    p_bands.add_argument("--limit", type=int, default=6)

    p_branch = sub.add_parser("branch", help="Expand one (R2,C2,Δ2,C1) branch toward D1")
    p_branch.add_argument("--r2", type=int, required=True)
    p_branch.add_argument("--c2", type=int, required=True)
    p_branch.add_argument("--delta2", type=int, required=True)
    p_branch.add_argument("--c1", type=int, required=True)
    p_branch.add_argument("--puzzle", type=int, default=135)

    args = ap.parse_args()
    if args.cmd == "key":
        return cmd_key(args.value)
    if args.cmd == "tier":
        return cmd_tier(args.n, include_trailing=not args.no_trailing)
    if args.cmd == "bands":
        return cmd_bands(args.n, limit=args.limit)
    if args.cmd == "branch":
        return cmd_branch(args.r2, args.c2, args.delta2, args.c1, puzzle=args.puzzle)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
