#!/usr/bin/env python3
"""
C-Theory cost analysis and address search for Bitcoin puzzle #71.

Puzzle #71 has NO on-chain public key — Pollard kangaroo on Q_wrap is impossible.
Phases 0–2 enumerate R1 via (R2, C2, Δ2); Phase 3 uses k = R1³ + C1·R1² + D1 + address check.

Classical ~2^35.5 kangaroo applies only when pubkey Q is known (not #71).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
from pathlib import Path

from kangaroo_solver.ctheory import (
    C1_VALUES,
    C2_VALUES,
    VERIFIED,
    decompose_level1,
    decompose_level2,
    estimate_costs,
    fused_r2,
    r2_search_window,
    s3_deterministic,
    verify_table,
    wrapped_ct_window,
)
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.secp256k1 import G, compress_pubkey, point_add, scalar_mul

TARGET_ADDRESS = "1PWo3JeB9jrGwfHDNpdGK54CRas7fsVzXU"
TARGET_H160 = bytes.fromhex("f6f5431d25bbf7b12e8add9af5e3475c44a0a5b8")
TRAILING_138 = 0x677C41C59A37363851BBA21A2DB1A8EB95
LOW71 = TRAILING_138 & ((1 << 71) - 1)


def ripemd160(data: bytes) -> bytes:
    return hashlib.new("ripemd160", data).digest()


def hash160_pubkey(comp: bytes) -> bytes:
    return ripemd160(hashlib.sha256(comp).digest())


def check_key(k: int) -> bool:
    pt = scalar_mul(k, G)
    if pt is None:
        return False
    comp = bytes.fromhex(compress_pubkey(pt))
    return hash160_pubkey(comp) == TARGET_H160


def d1_bounds(r1: int, c1: int, lo: int, hi: int) -> tuple[int, int] | None:
    """Valid D1 range so k = R1³ + C1·R1² + D1 lies in [lo, hi]."""
    base = r1**3 + c1 * r1 * r1
    d1_lo = max(0, lo - base)
    d1_hi = min(r1 * r1 - 1, hi - base)
    if d1_lo > d1_hi:
        return None
    return d1_lo, d1_hi


def scan_d1_range(
    r1: int,
    c1: int,
    d1_lo: int,
    d1_hi: int,
    *,
    target_h160: bytes = TARGET_H160,
    report_every: int = 500_000,
) -> int | None:
    """Incremental EC scan: k = R1³ + C1·R1² + D1 for D1 ∈ [d1_lo, d1_hi]."""
    base = r1**3 + c1 * r1 * r1
    width = d1_hi - d1_lo + 1
    if width <= 0:
        return None

    k0 = base + d1_lo
    pos = scalar_mul(k0, G)
    if pos is None:
        return None

    step = scalar_mul(1, G)
    comp = bytes.fromhex(compress_pubkey(pos))
    if hash160_pubkey(comp) == target_h160:
        return k0

    for i in range(1, width):
        pos = point_add(pos, step)
        if pos is None:
            continue
        comp = bytes.fromhex(compress_pubkey(pos))
        if hash160_pubkey(comp) == target_h160:
            return base + d1_lo + i
        if report_every and i % report_every == 0:
            print(f"    d1 progress {i:,}/{width:,}", flush=True)

    return None


def cubic_search(
    *,
    lo: int,
    hi: int,
    r2_pct: float = 0.01,
    max_delta2: int | None = None,
    delta2_stride: int = 1,
    low71_margin: int = 0,
    anchor: int = LOW71,
) -> int | None:
    """
    C-Theory Phases 0–2 + Phase 3 address search.

  For each (R2, C2, Δ2) → R1 and C1, scan D1 around the LOW71 anchor:
  d1_center = anchor - (R1³ + C1·R1²), then d1_center ± low71_margin.
    """
    fused, r2_lo, r2_hi = r2_search_window(71, r2_pct)
    print("C-Theory cubic search — puzzle #71", flush=True)
    print(f"  FUSED R2={fused:.1f}  window [{r2_lo},{r2_hi}]", flush=True)
    print(f"  anchor={anchor:#x}  d1_margin=±{low71_margin:,}", flush=True)
    print(f"  delta2_stride={delta2_stride}", flush=True)

    checked = 0
    t0 = time.time()
    slots = 0

    for r2 in range(r2_lo, r2_hi + 1):
        for c2 in C2_VALUES:
            delta_limit = r2 * r2
            if max_delta2 is not None:
                delta_limit = min(delta_limit, max_delta2)

            for delta2 in range(0, delta_limit, delta2_stride):
                r1 = r2**3 + c2 * r2**2 + delta2
                if r1 < 1:
                    continue

                for c1 in C1_VALUES:
                    bounds = d1_bounds(r1, c1, lo, hi)
                    if bounds is None:
                        continue

                    d1_lo_puzzle, d1_hi_puzzle = bounds
                    base = r1**3 + c1 * r1 * r1
                    d1_center = anchor - base

                    scan_lo = max(d1_lo_puzzle, d1_center - low71_margin)
                    scan_hi = min(d1_hi_puzzle, d1_center + low71_margin)
                    if scan_lo > scan_hi:
                        continue

                    slots += 1
                    width = scan_hi - scan_lo + 1
                    checked += width

                    if width <= 5_000_000:
                        hit = scan_d1_range(r1, c1, scan_lo, scan_hi, report_every=0)
                    else:
                        # Chunk wide scans
                        hit = None
                        chunk = 2_000_000
                        for start in range(scan_lo, scan_hi + 1, chunk):
                            end = min(scan_hi, start + chunk - 1)
                            hit = scan_d1_range(r1, c1, start, end, report_every=0)
                            if hit:
                                break

                    if hit is not None:
                        elapsed = time.time() - t0
                        print(
                            f"\n*** SOLVED k={hit:#x} slots={slots} checked≈{checked:,} "
                            f"({elapsed:.1f}s) ***",
                            flush=True,
                        )
                        print(
                            f"  R2={r2} C2={c2} Δ2={delta2} R1={r1} C1={c1}",
                            flush=True,
                        )
                        return hit

                    if slots % 500 == 0:
                        rate = checked / max(time.time() - t0, 1e-9)
                        print(
                            f"  slots={slots:,} checked≈{checked:,} ({rate:,.0f} keys/s) "
                            f"r2={r2}",
                            flush=True,
                        )

    elapsed = time.time() - t0
    print(f"\nMiss: {slots:,} slots, ~{checked:,} keys in {elapsed:.1f}s", flush=True)
    return None


def self_test() -> bool:
    """Validate cubic search on solved puzzle #70 (exact hierarchy params)."""
    p = get_puzzle(70)
    if not p or not p.private_key:
        print("self-test: puzzle 70 key missing", file=sys.stderr)
        return False

    k_true = int(p.private_key, 16)
    r1, c1, d1 = decompose_level1(k_true)
    r2, c2, delta2 = decompose_level2(r1)
    h160 = bytes.fromhex(p.hash160)

    print("self-test: puzzle #70", flush=True)
    print(f"  k={k_true:#x}", flush=True)
    print(f"  R2={r2} C2={c2} Δ2={delta2} R1={r1} C1={c1} D1={d1}", flush=True)

    # Scan narrow band around known D1
    hit = scan_d1_range(r1, c1, max(0, d1 - 3), d1 + 3, target_h160=h160, report_every=0)
    if hit != k_true:
        print(f"self-test FAILED: got {hit}", file=sys.stderr)
        return False

    print("self-test PASSED", flush=True)
    return True


def format_cost_report(n: int = 71) -> str:
    costs = estimate_costs(n)
    fused, r2_lo, r2_hi = r2_search_window(n)
    ww = wrapped_ct_window(costs.r1_estimate, 1, costs.wrapped_window)

    lines = [
        "# C-Theory Analysis — Puzzle #71",
        "",
        "## Critical constraint: address-only target",
        "",
        f"- **Address:** `{TARGET_ADDRESS}`",
        f"- **On-chain pubkey:** none (cannot run Pollard kangaroo on Q)",
        f"- **Puzzle range:** `[2^70, 2^71)` — **~2^70** address checks for full brute",
        f"- **LOW71 anchor** (low 71 bits of TRAILING_138): `{LOW71:#x}`",
        "",
        "## Phase 0 — S3 (deterministic)",
        "",
        f"`S3 = floor(2^((N-1)/27))` → **{costs.s3}** for N={n}",
        "",
        "## Phase 1 — FUSED R2 prediction",
        "",
        f"| Model | R2 estimate (N={n}) |",
        f"|-------|---------------------|",
        f"| FUSED mean | **{fused_r2(n):.1f}** |",
        f"| Search window (±1%) | **{r2_lo}–{r2_hi}** ({costs.r2_candidates} candidates) |",
        "",
        "## Phase 2 — R1 from Δ2 enumeration",
        "",
        f"- Slots: {costs.r2_candidates} R2 × 3 C2 = **{costs.phase2_slots}**",
        f"- Per slot: Δ2 ∈ [0, R2²) — ~{int(fused_r2(n))**2:,} values per (R2,C2)",
        f"- Estimated EC work (kangaroo per slot, needs pubkey): **~{costs.phase2_ops:,}** ops",
        "",
        "## Phase 3 — D1 via cubic identity (address check)",
        "",
        f"- Formula: `k = R1³ + C1·R1² + D1`, D1 ∈ [0, R1²)",
        f"- Per exact R1: up to **R1² ≈ 2^{2 * math.log2(max(costs.r1_estimate, 2)):.0f}** address checks",
        f"- With pubkey + Wrapped CT: kangaroo ≈ **2^{math.log2(costs.phase3_kangaroo_ops):.1f}** ops",
        f"- **Practical #71 combo:** Phase 2 slots × D1 window around LOW71 anchor",
        "",
        "## Comparison",
        "",
        f"| Method | Expected work | Feasible on CPU? |",
        f"|--------|---------------|------------------|",
        f"| Classical kangaroo (needs pubkey) | 2^{n/2:.1f} ≈ {costs.classical_kangaroo_ops:.2e} | N/A — no pubkey |",
        f"| Full address brute | 2^70 ≈ {2**70:.2e} | No (GPU farm) |",
        f"| LOW71 ±24b direct scan | 2^24 ≈ 1.7×10^7 | Yes (minutes) |",
        f"| C-Theory + LOW71 anchor | phase2 × (2×margin+1) | Yes if margin small |",
        "",
        "## Verdict",
        "",
        costs.note,
        "",
        "**~2^36 is NOT applicable to puzzle #71** without a pubkey. That complexity is",
        "Pollard kangaroo on a 71-bit ECDLP interval when Q is known.",
        "",
        "Correct address-only pipeline:",
        "",
        "1. FUSED R2 window → enumerate (R2, C2, Δ2) → R1 candidates",
        "2. For each R1, C1: `d1 = LOW71 − (R1³ + C1·R1²)` ± margin",
        "3. Incremental EC + HASH160 address check on each candidate k",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--report", action="store_true", help="Print cost analysis (default)")
    ap.add_argument("--verify-table", action="store_true", help="Verify C-Theory table vs CSV keys")
    ap.add_argument("--self-test", action="store_true", help="Validate cubic scan on puzzle #70")
    ap.add_argument("--search", action="store_true", help="Run C-Theory + LOW71 cubic search")
    ap.add_argument("--r2-pct", type=float, default=0.01)
    ap.add_argument("--max-delta2", type=int, default=None, help="Cap Δ2 enumeration (default: full R2²)")
    ap.add_argument("--delta2-stride", type=int, default=1)
    ap.add_argument("--low71-margin", type=int, default=1 << 23, help="D1 scan ± around LOW71 anchor")
    ap.add_argument("-o", "--output", type=Path, default=Path("output/ctheory_puzzle71.md"))
    args = ap.parse_args()

    if args.verify_table:
        errs = verify_table()
        if errs:
            print("Table verification FAILED:", file=sys.stderr)
            for e in errs:
                print(f"  {e}", file=sys.stderr)
            return 1
        print(f"Verified {len(VERIFIED)} C-Theory rows against puzzle CSV keys.")
        return 0

    if args.self_test:
        return 0 if self_test() else 1

    report = format_cost_report(71)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report)

    payload = {
        "puzzle": 71,
        "costs": estimate_costs(71).__dict__,
        "fused_r2": fused_r2(71),
        "s3": s3_deterministic(71),
        "low71": hex(LOW71),
        "target_address": TARGET_ADDRESS,
        "has_pubkey": False,
    }
    json_path = args.output.with_suffix(".json")
    json_path.write_text(json.dumps(payload, indent=2))

    print(report)
    print(f"\nWrote {args.output} and {json_path}")

    if args.search:
        puzzle = get_puzzle(71)
        if not puzzle:
            print("puzzle #71 missing", file=sys.stderr)
            return 1
        k = cubic_search(
            lo=puzzle.range_min,
            hi=puzzle.range_max,
            r2_pct=args.r2_pct,
            max_delta2=args.max_delta2,
            delta2_stride=args.delta2_stride,
            low71_margin=args.low71_margin,
        )
        if k:
            sol = Path("output/solution_puzzle71_ctheory.txt")
            sol.write_text(f"puzzle=71\nprivate_key={k:064x}\naddress={TARGET_ADDRESS}\n")
            print(f"Saved {sol}")
            return 0
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
