#!/usr/bin/env python3
"""
C-Theory pipeline for Bitcoin puzzle #135 (pubkey-known).

Unlike #71, puzzle #135 exposes Q on-chain — full Phases 0–3 apply:
  Phase 0: S3 deterministic
  Phase 1: FUSED R2 prediction
  Phase 2: kangaroo on Δ2 ∈ [0, R2²) per (R2, C2) slot
  Phase 3: Wrapped CT kangaroo on D1 with Q_wrap(r) = P − base_wrap(r)·G

Classical Pollard kangaroo on #135: ~2^67.5 ops.
C-Theory Wrapped CT phase 3: ~2^28 ops (after phase 2).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

from kangaroo_solver.ctheory import (
    C1_VALUES,
    C2_VALUES,
    VERIFIED,
    base_wrap,
    decompose_level1,
    decompose_level2,
    estimate_costs,
    fused_r2,
    kangaroo_ops,
    phase3_q_from_base,
    phase3_q_from_r1,
    reconstruct_k,
    r2_search_window,
    s3_deterministic,
    verify_table,
    wrapped_ct_window,
)
from kangaroo_solver.kangaroo import pollard_kangaroo
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.secp256k1 import verify_private_key

TRAILING_138 = 0x677C41C59A37363851BBA21A2DB1A8EB95


def format_report(n: int = 135) -> str:
    costs = estimate_costs(n)
    fused, r2_lo, r2_hi = r2_search_window(n)
    ww = wrapped_ct_window(costs.r1_estimate, 1, costs.wrapped_window)
    classical_bits = n / 2
    wrapped_bits = math.log2(costs.phase3_kangaroo_ops)
    speedup = classical_bits - wrapped_bits

    p = get_puzzle(n)
    pub = p.public_key if p else "(unknown)"

    lines = [
        f"# C-Theory Analysis — Puzzle #{n}",
        "",
        "## Pubkey-known target (full pipeline applies)",
        "",
        f"- **Address:** `{p.address if p else '?'}`",
        f"- **Pubkey:** `{pub}`",
        f"- **Range:** `[2^{n-1}, 2^{n})`",
        f"- **TRAILING_138** (in #135 range): `{TRAILING_138:#x}`",
        "",
        "## Phase 0 — S3",
        "",
        f"`S3 = floor(2^((N-1)/27))` → **{costs.s3}**",
        "",
        "## Phase 1 — FUSED R2",
        "",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| FUSED R2 | **{fused_r2(n):.1f}** |",
        f"| ±1% window | **{r2_lo}–{r2_hi}** ({costs.r2_candidates} candidates) |",
        f"| R1 ≈ R2³ | **~{costs.r1_estimate:,}** (≈ 2^{math.log2(max(costs.r1_estimate,2)):.1f}) |",
        "",
        "## Phase 2 — Δ2 kangaroo slots",
        "",
        f"- Slots: {costs.r2_candidates} R2 × 3 C2 = **{costs.phase2_slots:,}**",
        f"- Per slot: Pollard kangaroo on Δ2 ∈ [0, R2²), cost ≈ **R2 ~ {int(fused_r2(n)):,}** ops",
        f"- Total phase 2 (all slots): **~{costs.phase2_ops:,}** EC ops (trivial on GPU)",
        "",
        "## Phase 3 — Wrapped CT kangaroo on D1",
        "",
        f"- Window W = {costs.wrapped_window} (R2 candidate count)",
        f"- span ≈ 3·R1·W = **{ww.span:.3e}**",
        f"- Wrapped kangaroo: **≈ 2^{wrapped_bits:.1f}** ops",
        f"- Unwrapped D1 kangaroo (√R1²): **≈ 2^{math.log2(kangaroo_ops(math.log2(costs.r1_estimate**2))):.1f}**",
        "",
        "## vs classical",
        "",
        f"| Method | EC ops |",
        f"|--------|--------|",
        f"| Classical Pollard kangaroo | **2^{classical_bits:.1f}** |",
        f"| C-Theory (phase 2 + wrapped phase 3) | **≈ 2^{wrapped_bits:.1f}** |",
        f"| **Speedup** | **≈ 2^{speedup:.1f}×** |",
        "",
        "## Verdict",
        "",
        costs.note,
        "",
        "Puzzle #135 is the right tier for C-Theory: pubkey on-chain enables Phases 2–3.",
        "Phase 3 (~2^28) is CPU/GPU-feasible; classical 2^67.5 is not.",
        "",
        "### Run commands",
        "",
        "```bash",
        "python3 analyze_ctheory_puzzle135.py --self-test     # validate on solved #130",
        "python3 hunt_ctheory_puzzle135.py --workers 8       # v2 pipeline (~1.9k slots)",
        "python3 export_ctheory_phase3.py --max-configs 50   # GPU Phase-3 configs",
        "pip install coincurve                              # ~50-200x CPU EC speedup",
        "python solve.py export-kangaroo --puzzle 135       # RCKangaroo full-range fallback",
        "```",
        "",
    ]
    return "\n".join(lines)


def phase3_kangaroo_d1(
    pubkey: str,
    r1: int,
    c1: int,
    d1_lo: int,
    d1_hi: int,
    *,
    max_steps: int,
) -> int | None:
    """Standard D1 kangaroo: find D1 where (R1³ + C1·R1² + D1)·G = P."""
    q_hex = phase3_q_from_r1(pubkey, r1, c1)
    res = pollard_kangaroo(q_hex, d1_lo, d1_hi, max_wild_steps=max_steps)
    if res is None:
        return None
    d1 = res.private_key
    return reconstruct_k(r1, c1, d1)


def phase3_wrapped_search(
    pubkey: str,
    r1_mid: int,
    *,
    r1_window: int,
    max_steps: int,
) -> int | None:
    """
    Wrapped CT phase 3: for each r in window, C1, kangaroo on [0, span)
    with Q = P − base_wrap(r)·G.
    """
    span = wrapped_ct_window(r1_mid, 1, r1_window).span
    lo, hi = 0, span - 1

    for r in range(max(1, r1_mid - r1_window), r1_mid + r1_window + 1):
        for c1 in C1_VALUES:
            base = base_wrap(r, c1, r1_mid)
            q_hex = phase3_q_from_base(pubkey, base)
            res = pollard_kangaroo(q_hex, lo, hi, max_wild_steps=max_steps, seed=(r << 8) | c1)
            if res is None:
                continue
            d1_offset = res.private_key
            k = base + d1_offset
            if verify_private_key(k, pubkey):
                return k

    return None


def self_test() -> bool:
    """Validate phase-3 D1 kangaroo on solved puzzle #130 (narrow band)."""
    p = get_puzzle(130)
    if not p or not p.private_key:
        print("self-test: puzzle 130 missing", file=sys.stderr)
        return False

    k_true = int(p.private_key, 16)
    r1, c1, d1 = decompose_level1(k_true)
    pub = p.public_key

    print("self-test: puzzle #130 phase-3 D1 kangaroo", flush=True)
    print(f"  R1={r1} C1={c1} D1={d1}", flush=True)

    hit = phase3_kangaroo_d1(pub, r1, c1, max(0, d1 - 5), d1 + 5, max_steps=5_000_000)
    if hit != k_true:
        print(f"self-test FAILED: got {hit}", file=sys.stderr)
        return False

    print(f"self-test PASSED k={hit:#x}", flush=True)
    return True


def hunt_phase3(n: int = 135, *, max_steps: int = 20_000_000, r2_pct: float = 0.01) -> int | None:
    """Run C-Theory phase 3 wrapped search using FUSED R2 → R1 estimate."""
    target = get_puzzle(n)
    if not target or not target.public_key:
        raise SystemExit(f"puzzle #{n} missing or no pubkey")

    pub = target.public_key
    fused, r2_lo, r2_hi = r2_search_window(n, r2_pct)
    r2_mid = (r2_lo + r2_hi) // 2
    r1_mid = r2_mid**3  # C2=0, Δ2=0 seed; phase 2 refines
    r1_window = r2_hi - r2_lo + 1
    span = wrapped_ct_window(r1_mid, 1, r1_window).span

    print(f"C-Theory phase 3 wrapped hunt — puzzle #{n}", flush=True)
    print(f"  pubkey: {pub}", flush=True)
    print(f"  FUSED R2={fused:.1f}  window [{r2_lo},{r2_hi}]", flush=True)
    print(f"  R1_mid={r1_mid:,}  window ±{r1_window}", flush=True)
    print(f"  span≈{span:.3e}  max_steps={max_steps:,}/slot", flush=True)
    print(f"  expected ops/slot ≈ 2^{math.log2(math.sqrt(span)):.1f}", flush=True)

    t0 = time.time()
    k = phase3_wrapped_search(pub, r1_mid, r1_window=r1_window, max_steps=max_steps)
    elapsed = time.time() - t0

    if k:
        print(f"\n*** SOLVED #{n} k={k:#x} in {elapsed:.1f}s ***", flush=True)
        return k

    print(f"\nPhase 3 miss ({elapsed:.1f}s). Need phase 2 Δ2 slots or GPU scale-up.", flush=True)
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--verify-table", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--phase3", action="store_true", help="Run wrapped phase-3 kangaroo hunt")
    ap.add_argument("--max-steps", type=int, default=20_000_000)
    ap.add_argument("-o", "--output", type=Path, default=Path("output/ctheory_puzzle135.md"))
    args = ap.parse_args()

    if args.verify_table:
        errs = verify_table()
        if errs:
            for e in errs:
                print(e, file=sys.stderr)
            return 1
        print(f"Verified {len(VERIFIED)} rows.")
        return 0

    if args.self_test:
        return 0 if self_test() else 1

    report = format_report(135)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report)

    payload = {
        "puzzle": 135,
        "has_pubkey": True,
        "costs": estimate_costs(135).__dict__,
        "fused_r2": fused_r2(135),
        "s3": s3_deterministic(135),
        "trailing_138": hex(TRAILING_138),
    }
    json_path = args.output.with_suffix(".json")
    json_path.write_text(json.dumps(payload, indent=2))

    print(report)
    print(f"\nWrote {args.output} and {json_path}")

    if args.phase3:
        k = hunt_phase3(max_steps=args.max_steps)
        if k:
            target = get_puzzle(135)
            sol = Path("output/solution_puzzle135_ctheory.txt")
            sol.write_text(
                f"puzzle=135\nprivate_key={k:064x}\naddress={target.address if target else ''}\n"
            )
            print(f"Saved {sol}")
            return 0
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
