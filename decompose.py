#!/usr/bin/env python3
"""
Continue C-Theory decomposition — 5-level cubic hierarchy.

  k  = R1³ + C1·R1² + D1
  R1 = R2³ + C2·R2² + Δ2
  R2 = S3³ + γ3·S3² + δ3
  S3 = S4³ + γ4·S4² + δ4
  S4 = S5³ + γ5·S5² + δ5

Examples:
  python3 decompose.py tier 135 --no-trailing
  python3 decompose.py delta2 135 --r2 31704 --c2 0
  python3 decompose.py phase2 135 --r2 31704 --c2 0
  python3 export_ctheory_phase2.py --r2 31704 --c2 0
  python3 decompose.py branch --r2 31704 --c2 0 --c1 2 --hint-index 1
  python3 decompose.py key 0x677c41c59a37363851bba21a2db1a8eb95  # TRAILING (≠ k135)
"""

from __future__ import annotations

import argparse
import math
import sys

from kangaroo_solver.ctheory import (
    TRAILING_138,
    d1_kangaroo_budget_for_slot,
    d1_window_bounds,
    decompose_full,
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
from kangaroo_solver.phase2 import feasible_delta2_interval
from kangaroo_solver.phase2_search import build_phase2_candidates
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.research import (
    DEFAULT_DELTA2_HINTS_MAX,
    c1_search_order,
    c2_search_order,
    sequence_delta2_gap5_predict,
    sequence_g3_bands,
    sequence_g4_bands,
    sequence_g5_for_s4,
    sequence_r2_gap5_predict,
    strategic_delta2_hints,
    trailing_full_chain,
)
from kangaroo_solver.secp256k1 import compress_pubkey, scalar_mul, verify_private_key


def _fmt(n: int) -> str:
    return f"{n:,}"


def _puzzle_range(puzzle: int) -> tuple[int, int]:
    target = get_puzzle(puzzle)
    if not target:
        raise SystemExit(f"puzzle #{puzzle} not found")
    return target.range_min, target.range_max


def _resolve_delta2(
    puzzle: int,
    r2: int,
    c2: int,
    *,
    delta2: int | None,
    hint_index: int,
) -> tuple[int, tuple[int, ...], bool]:
    lo, hi = _puzzle_range(puzzle)
    hints = strategic_delta2_hints(r2, c2, lo, hi, puzzle)
    if delta2 is not None:
        return delta2, hints, True
    if not hints:
        raise SystemExit(f"no feasible Δ2 hints for R2={r2} C2={c2} on puzzle #{puzzle}")
    if hint_index < 0 or hint_index >= len(hints):
        raise SystemExit(
            f"hint-index {hint_index} out of range (0..{len(hints) - 1}); "
            f"use `decompose.py delta2 {puzzle} --r2 {r2} --c2 {c2}`"
        )
    return hints[hint_index], hints, False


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
            print(f"  verify_private_key(TRAILING, P) = {verify_private_key(TRAILING_138, target.public_key)}")
    elif n == 135:
        print("  TRAILING  : excluded (--no-trailing)")

    target = get_puzzle(n)
    if target and target.public_key:
        print()
        print(f"Pubkey P (ground truth): {target.public_key}")
        if n == 135 and gap and not include_trailing:
            c2 = c2_search_order(n)[0]
            c1 = c1_search_order(n)[0]
            hints = strategic_delta2_hints(gap, c2, target.range_min, target.range_max, n)
            d2 = hints[0] if hints else 0
            pred = sequence_delta2_gap5_predict(n, gap, c2)
            print()
            print("Lead branch (--no-trailing):")
            print(f"  R2={_fmt(gap)}  C2={c2}  Δ2={_fmt(d2)}  C1={c1}")
            if pred is not None:
                print(f"  gap-5 Δ2 predict = {_fmt(pred)}  (hint[0]{' ✓' if d2 == pred else ''})")
            print(f"  next: decompose.py delta2 {n} --r2 {gap} --c2 {c2}")
            print(f"        decompose.py branch --r2 {gap} --c2 {c2} --c1 {c1}")

    if target and target.private_key:
        print()
        print("Known solution decomposition:")
        return cmd_key(int(target.private_key, 16))
    print()
    print(
        "Below R2: strategic Δ2 hints → (R2,C2,Δ2,C1) branch → Phase 3 D1 kangaroo on Q = P−base·G."
    )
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


def cmd_delta2(puzzle: int, r2: int, c2: int, *, limit: int) -> int:
    target = get_puzzle(puzzle)
    if not target:
        print(f"puzzle #{puzzle} not found", file=sys.stderr)
        return 1
    lo, hi = target.range_min, target.range_max
    bounds = feasible_delta2_interval(r2, c2, lo, hi)
    if bounds is None:
        print(f"No feasible Δ2 for R2={_fmt(r2)} C2={c2} in puzzle #{puzzle} range.")
        return 1
    d_lo, d_hi = bounds
    base = r2**3 + c2 * r2**2
    hints = strategic_delta2_hints(r2, c2, lo, hi, puzzle)
    pred = sequence_delta2_gap5_predict(puzzle, r2, c2)

    print("=" * 72)
    print(f"Phase 2 Δ2 hints — puzzle #{puzzle}  R2={_fmt(r2)}  C2={c2}")
    print("=" * 72)
    print(f"Feasible Δ2: [{_fmt(d_lo)}, {_fmt(d_hi)}]  ({d_hi - d_lo + 1:,} values)")
    if pred is not None:
        print(f"gap-5 Δ2 predict: {_fmt(pred)}")
    if target.public_key:
        print(f"Pubkey P: {target.public_key}")
    print()
    print(f"{'rank':>4}  {'Δ2':>14}  {'R1':>18}  {'Q (wild target)':>42}")
    print("-" * 84)

    shown = 0
    for i, d2 in enumerate(hints):
        if shown >= limit:
            break
        r1 = base + d2
        q = phase3_q_from_r1(target.public_key, r1, c1_search_order(puzzle)[0]) if target.public_key else "—"
        tag = ""
        if pred is not None and d2 == pred:
            tag = " gap5"
        elif i == 0:
            tag = " hint[0]"
        print(f"{i:>4}  {d2:>14,}  {r1:>18,}  {q}{tag}")
        shown += 1

    if len(hints) > limit:
        print(f"\n… {len(hints)} feasible hints total; showing top {limit} (export cap = {DEFAULT_DELTA2_HINTS_MAX})")
    print()
    print("Use `decompose.py branch --r2 … --c2 … --c1 …` (defaults to hint[0]).")
    return 0


def cmd_phase2(puzzle: int, r2: int, c2: int, *, limit: int, probe_steps: int) -> int:
    target = get_puzzle(puzzle)
    if not target or not target.public_key:
        print(f"puzzle #{puzzle} missing pubkey", file=sys.stderr)
        return 1
    lo, hi = target.range_min, target.range_max
    cands = build_phase2_candidates(
        puzzle, r2, c2,
        pubkey=target.public_key,
        k_lo=lo,
        k_hi=hi,
        max_hints=limit,
    )
    if not cands:
        print(f"No Phase-2 candidates for R2={r2} C2={c2}")
        return 1

    print("=" * 72)
    print(f"Phase 2 → Phase 3 candidates  puzzle #{puzzle}  R2={_fmt(r2)}  C2={c2}")
    print("=" * 72)
    print(f"Pubkey P: {target.public_key}")
    print(f"Candidates: {len(cands)}  (strategic Δ2 hints → Q = P−base·G)")
    print()
    print(f"{'rank':>4}  {'Δ2':>14}  {'R1':>18}  {'C1':>2}  {'D1 bits':>7}  {'ops≈':>6}  Q")
    print("-" * 100)
    for c in cands:
        print(
            f"{c.hint_rank:>4}  {c.delta2:>14,}  {c.r1:>18,}  {c.c1:>2}  "
            f"{c.d1_width_bits:>7}  2^{c.ops_bits:<4.1f}  {c.q_hex}"
        )

    if probe_steps > 0:
        from kangaroo_solver.phase2_search import phase2_probe

        print(f"\nProbe ({probe_steps:,} steps per candidate)…")
        for c in cands[: min(4, len(cands))]:
            k = phase2_probe(c, probe_steps=probe_steps)
            status = f"SOLVED k={k:#x}" if k else "miss"
            print(f"  hint[{c.hint_rank}] Δ2={c.delta2:,}: {status}")
    print("\nNext: decompose.py branch …  or  export_ctheory_gpu_d1.py")
    return 0


def cmd_branch(
    r2: int,
    c2: int,
    c1: int,
    *,
    puzzle: int,
    delta2: int | None,
    hint_index: int,
) -> int:
    delta2, hints, explicit = _resolve_delta2(
        puzzle, r2, c2, delta2=delta2, hint_index=hint_index,
    )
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
    d1_label = "d1_full"
    d1_pct = 0.05 if puzzle >= 130 else 0.0
    if d1_pct > 0:
        from kangaroo_solver.research import strategic_d1_centers

        centers = strategic_d1_centers(r1, puzzle)
        if centers:
            d1_lo, d1_hi = d1_window_bounds(r1, c1, lo, hi, centers[0][0], d1_pct)
            d1_label = centers[0][1]

    print("=" * 72)
    print(f"Branch puzzle #{puzzle}")
    print("=" * 72)
    if explicit:
        hint_note = f"Δ2={_fmt(delta2)} (explicit)"
    else:
        rank = hints.index(delta2)
        hint_note = f"Δ2={_fmt(delta2)} (hint[{rank}] of {len(hints)})"
    print(f"R2={_fmt(r2)}  C2={c2}  {hint_note}")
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
        _, _, steps = d1_kangaroo_budget_for_slot(
            r1, c1, lo, hi, n=puzzle, d1_pct=d1_pct, for_gpu=False,
        )
        print()
        print("Pubkey-known phase 3 (D1 kangaroo):")
        print(f"  target P     : {target.public_key}")
        print(f"  wild Q = P−base·G: {q}")
        print(f"  D1 window    : {d1_label} ±{d1_pct*100:.0f}%·R1²")
        print(f"  find D1 ∈ [{_fmt(d1_lo)}, {_fmt(d1_hi)}]  ({width.bit_length()} bits, ~{width:,} values)")
        print(f"  verify: verify_private_key(base + D1, P) must be True")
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

    p_delta2 = sub.add_parser("delta2", help="List strategic Phase-2 Δ2 hints for (R2,C2)")
    p_delta2.add_argument("puzzle", type=int)
    p_delta2.add_argument("--r2", type=int, required=True)
    p_delta2.add_argument("--c2", type=int, required=True)
    p_delta2.add_argument("--limit", type=int, default=DEFAULT_DELTA2_HINTS_MAX)

    p_phase2 = sub.add_parser("phase2", help="Phase-2 candidates (Δ2 hints → Phase-3 Q/D1)")
    p_phase2.add_argument("puzzle", type=int)
    p_phase2.add_argument("--r2", type=int, required=True)
    p_phase2.add_argument("--c2", type=int, default=0)
    p_phase2.add_argument("--limit", type=int, default=DEFAULT_DELTA2_HINTS_MAX)
    p_phase2.add_argument("--probe-steps", type=int, default=0, help="Light D1 kangaroo probe per candidate")

    p_branch = sub.add_parser("branch", help="Expand one (R2,C2,Δ2,C1) branch toward D1")
    p_branch.add_argument("--r2", type=int, required=True)
    p_branch.add_argument("--c2", type=int, required=True)
    p_branch.add_argument("--c1", type=int, required=True)
    p_branch.add_argument("--delta2", type=int, default=None, help="Explicit Δ2 (default: hint[0])")
    p_branch.add_argument("--hint-index", type=int, default=0, help="Pick strategic hint by rank")
    p_branch.add_argument("--puzzle", type=int, default=135)

    args = ap.parse_args()
    if args.cmd == "key":
        return cmd_key(args.value)
    if args.cmd == "tier":
        return cmd_tier(args.n, include_trailing=not args.no_trailing)
    if args.cmd == "bands":
        return cmd_bands(args.n, limit=args.limit)
    if args.cmd == "delta2":
        return cmd_delta2(args.puzzle, args.r2, args.c2, limit=args.limit)
    if args.cmd == "phase2":
        return cmd_phase2(args.puzzle, args.r2, args.c2, limit=args.limit, probe_steps=args.probe_steps)
    if args.cmd == "branch":
        return cmd_branch(
            args.r2, args.c2, args.c1,
            puzzle=args.puzzle,
            delta2=args.delta2,
            hint_index=args.hint_index,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
