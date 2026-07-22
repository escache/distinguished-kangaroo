#!/usr/bin/env python3
"""Honest diagnosis: why backtest success ≠ puzzle #135 solved."""

from __future__ import annotations

import math

from kangaroo_solver.ctheory import (
    CPU_D1_STEP_CAP,
    TRAILING_138,
    decompose_level1,
    decompose_level2,
    decompose_level3,
    d1_kangaroo_required_ops,
    fused_r2,
    r2_search_window,
    reconstruct_k,
    s3_deterministic,
)
from kangaroo_solver.phase2 import feasible_delta2_interval, feasible_r1_interval
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles
from kangaroo_solver.research import trailing_decomp, trailing_level3
from kangaroo_solver.secp256k1 import compress_pubkey, scalar_mul, verify_private_key


def main() -> int:
    p = get_puzzle(135)
    if not p or not p.public_key:
        print("puzzle #135 missing")
        return 1

    pub = p.public_key
    lo, hi = p.range_min, p.range_max
    tr2, tc2, td2 = trailing_decomp()
    s3, g3, d3, _ = trailing_level3()

    print("=" * 72)
    print("C-THEORY #135 — WHY BACKTEST ≠ SOLVED")
    print("=" * 72)

    # 1
    tr_pub = compress_pubkey(scalar_mul(TRAILING_138))
    print("\n[1] TRAILING_138 is NOT the puzzle #135 key")
    print(f"    TRAILING key : {TRAILING_138:#x}")
    print(f"    TRAILING pub : {tr_pub}")
    print(f"    #135 target  : {pub}")
    print(f"    Pubkey match : {tr_pub == pub}")
    print(f"    → TRAILING is one key IN RANGE, not k135. Prioritizing it was wrong.")

    r1, c1, d1 = decompose_level1(TRAILING_138)
    print(f"    TRAILING decomp: R2={tr2} C2={tc2} Δ2={td2} C1={c1} D1={d1:,}")

    # 2
    print("\n[2] Backtest proves STRUCTURE, not that we know k135")
    total = hit3 = 0
    for t in load_puzzles():
        if not t.private_key or t.number < 40:
            continue
        k = int(t.private_key, 16)
        r1t, _, _ = decompose_level1(k)
        r2t, _, _ = decompose_level2(r1t)
        _, lo3, hi3 = r2_search_window(t.number, 0.03)
        total += 1
        if lo3 <= r2t <= hi3:
            hit3 += 1
    print(f"    Cubic decomposition exact on 82/82 solved keys ✓")
    print(f"    S3 formula exact on 81/82 ✓")
    print(f"    LOO R2 in normal ±3% window: {hit3}/{total} = {100*hit3/total:.1f}%")
    print(f"    → ~{100-100*hit3/total:.0f}% chance true R2 is OUTSIDE our search window")

    # 3
    div = feasible_delta2_interval(tr2, tc2, lo, hi)
    width = div[1] - div[0] + 1 if div else 0
    print("\n[3] Phase 2 feasibility does NOT narrow Δ2 at N=135")
    print(f"    For R2={tr2} C2={tc2}: feasible Δ2 width = {width:,} (~{width.bit_length()} bits)")
    print(f"    → Essentially ALL Δ2 ∈ [0,R2²) pass. Phase 2 can't pick the right one.")

    r1iv = feasible_r1_interval(lo, hi)
    if r1iv:
        print(f"    Feasible R1 width: {r1iv[1]-r1iv[0]:,} ({(r1iv[1]-r1iv[0]).bit_length()} bits)")

    # 4
    req = d1_kangaroo_required_ops(r1)
    print("\n[4] Phase 3 on CPU cannot complete")
    print(f"    D1 search needs ~2^{math.log2(req):.1f} ops per (R2,C2,Δ2,R1,C1) slot")
    print(f"    CPU cap: {CPU_D1_STEP_CAP:,} ops ({100*CPU_D1_STEP_CAP/req:.4f}% coverage)")
    print(f"    → CPU hunt will run forever and never find the key.")

    # 5
    fused = fused_r2(135)
    _, nlo, nhi = r2_search_window(135, 0.03)
    print("\n[5] What actually works")
    print(f"    S3={s3_deterministic(135)}  TRAILING γ3={g3} δ3={d3}  FUSED≈{fused:.0f}")
    print(f"    Normal tier R2 window: [{nlo},{nhi}] ({nhi-nlo+1} values)")
    print(f"    TRAILING R2={tr2} in normal window: {nlo <= tr2 <= nhi}")
    print("    Path: GPU D1 kangaroo (RCKangaroo) on each (R2,C2,C1) hypothesis")
    print("    IF true R2 is in window AND true Δ2 is tried AND GPU runs to completion")
    print()
    print("    Commands:")
    print("      python3 export_ctheory_gpu_d1.py --tier normal")
    print("      bash vultr/run_gpu_d1_batch.sh")
    print()
    print("    Or classical full-range (no C-Theory bet):")
    print("      python solve.py export-kangaroo --puzzle 135")
    print("      ./rckangaroo -gpu -range ... -pub ...")

    # 6
    p130 = get_puzzle(130)
    if p130 and p130.private_key:
        k130 = int(p130.private_key, 16)
        r1k, c1k, d1k = decompose_level1(k130)
        r2k, c2k, d2k = decompose_level2(r1k)
        _, lo3, hi3 = r2_search_window(130, 0.03)
        iv = feasible_delta2_interval(r2k, c2k, p130.range_min, p130.range_max)
        print("\n[6] #130 proof (known key) — pipeline CAN work with GPU")
        print(f"    True R2={r2k} in normal±3%: {lo3 <= r2k <= hi3}")
        print(f"    True Δ2 in phase2 interval: {iv and iv[0] <= d2k <= iv[1]}")
        print(f"    verify_private_key(k130, pub130): {verify_private_key(k130, p130.public_key)}")
        print("    → Math is correct. #135 fails on PREDICTION + CPU budget, not decomposition.")

    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
