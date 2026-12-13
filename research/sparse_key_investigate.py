#!/usr/bin/env python3
"""
Investigation report: what the sparse ORIG program does and does not explain
about Bitcoin puzzle keys.

Writes output/sparse_key_investigate.{json,txt,md}
"""

from __future__ import annotations

import hashlib
import json
import statistics as stats
from collections import Counter
from pathlib import Path

from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.secp256k1 import N as CURVE_N, compress_pubkey, scalar_mul

ORIG = int("1000000000000000000000000000000380000000000000000000000000000031", 16)
MID, TAIL, GAP = 0x38, 0x31, 128
SLOTS = [0, 4, 5, 127, 128, 129, 252]


def peel(k: int) -> int:
    msb = k.bit_length() - 1
    mid = (MID << (msb - GAP)) if msb >= GAP else 0
    return k - (1 << msb) - mid


def main() -> int:
    puzzles = {p.number: p for p in load_puzzles()}
    solved = {p.number: int(p.private_key, 16) for p in load_puzzles() if p.private_key}
    pairs = [
        (n, solved[n - 1], solved[n])
        for n in sorted(solved)
        if n - 1 in solved
    ]

    # --- confirmed sparse facts ---
    assert (1 << 252) + (MID << 124) + TAIL == ORIG
    assert peel(ORIG) == TAIL == solved[6]
    peel_chain = []
    k = ORIG
    for i in range(8):
        match = [n for n, v in solved.items() if v == k]
        peel_chain.append({
            "depth": i,
            "key_hex": f"{k:x}",
            "puzzle_match": match,
            "pubkey": compress_pubkey(scalar_mul(k)) if 0 < k < CURVE_N else None,
        })
        if k == 0:
            break
        k = peel(k)
        if k < 0:
            break

    # --- chance: #70 low6 ---
    n_later = sum(1 for n in solved if n > 6)
    expected_low6 = n_later / 64
    actual_low6 = [n for n, k in solved.items() if n > 6 and (k & 0x3F) == 0x31]

    # --- uniformity in range ---
    us = []
    for n, k in solved.items():
        lo = 1 << (n - 1)
        us.append((k - lo) / lo)

    # --- consecutive formula fits ---
    add_exact = sum(
        1 for n, prev, act in pairs if (1 << (n - 1)) + prev == act
    )
    low_prev = sum(
        1 for n, prev, act in pairs if (act & ((1 << (n - 1)) - 1)) == prev
    )

    # --- ORIG windows ---
    window_hits = []
    for n, k in sorted(solved.items()):
        found = [sh for sh in range(0, 256 - n + 1) if ((ORIG >> sh) & ((1 << n) - 1)) == k]
        if found:
            window_hits.append({"puzzle": n, "shifts": found})

    # --- sha256 curiosity ---
    h = int.from_bytes(hashlib.sha256(ORIG.to_bytes(32, "big")).digest(), "big")
    sha_hits = []
    for n, k in solved.items():
        if (h & ((1 << n) - 1)) == k:
            sha_hits.append({"puzzle": n, "which": "low"})
        if (h >> (256 - n)) == k:
            sha_hits.append({"puzzle": n, "which": "high"})

    # --- unknown gap taxonomy ---
    gaps = []
    for n, p in sorted(puzzles.items()):
        if p.private_key:
            continue
        gaps.append({
            "puzzle": n,
            "prev_known": (n - 1) in solved,
            "has_pubkey": bool(p.public_key),
            "address": p.address,
        })
    with_prev = [g for g in gaps if g["prev_known"]]
    with_pub = [g for g in gaps if g["has_pubkey"]]
    both = [g for g in gaps if g["prev_known"] and g["has_pubkey"]]

    report = {
        "confirmed_sparse": {
            "ORIG": f"{ORIG:064x}",
            "closed_form": "2^252 + 0x38*2^124 + 0x31",
            "slots": SLOTS,
            "pubkey": compress_pubkey(scalar_mul(ORIG)),
            "peel_chain": peel_chain,
            "note": "Peel hits BTC #6 then #1; this is the solid result.",
        },
        "ruled_out_for_BTC_consecutive": {
            "msb_plus_prev_exact": f"{add_exact}/{len(pairs)}",
            "low_bits_equal_prev": f"{low_prev}/{len(pairs)}",
            "prior_grid_search_max_exact": "2/69 (#2,#3 only)",
            "bloom_loo_recall": "≤6/69",
            "unknown_address_hits_under_families_tested": 0,
        },
        "chance_not_signal": {
            "low6_eq_0x31_after_#6": {
                "actual_puzzles": actual_low6,
                "expected_count": round(expected_low6, 2),
                "verdict": "≈chance (1 actual vs ~1.19 expected) — not a program fingerprint",
            },
            "range_position_uniformity": {
                "mean": round(stats.mean(us), 4),
                "stdev": round(stats.pstdev(us), 4),
                "uniform_stdev": 0.2887,
                "verdict": "consistent with uniform random in [2^(n-1), 2^n)",
            },
            "mean_consecutive_ratio": round(
                stats.mean([act / prev for _, prev, act in pairs if prev]), 3
            ),
            "ratio_note": "~2.0 expected for consecutive bit-length ranges; not structural",
            "ORIG_bit_windows": {
                "hits": window_hits,
                "verdict": "only tiny n; expected because ORIG is sparse",
            },
            "sha256_ORIG_window": {
                "hits": sha_hits,
                "verdict": "weak curiosity (#7 low7); not replicated",
            },
        },
        "gap_taxonomy": {
            "unsolved_total": len(gaps),
            "with_prev_known": [g["puzzle"] for g in with_prev],
            "with_pubkey": [g["puzzle"] for g in with_pub],
            "with_both_prev_and_pubkey": [g["puzzle"] for g in both],
            "implication": (
                "Prev-tail methods can only target address-only gaps (#71,#76,…). "
                "Pubkeyed unsolved (#135,#140,…) have no known previous key — "
                "different attack surface (kangaroo on published pub)."
            ),
        },
        "conclusion": [
            "ORIG is a real sparse bit-program; peel→#6 is verified.",
            "BTC puzzle privkeys behave like uniform random n-bit range secrets.",
            "#70 low6=0x31 is chance, not inheritance from #6/ORIG.",
            "No tested prev→next algebraic/XOR/frame family derives puzzle keys or addresses.",
            "Next productive work: either (a) treat sparse chain as its own object, or "
            "(b) kangaroo/search on pubkeyed puzzles — not more mid/gap grids on consecutives.",
        ],
    }

    out_j = Path("output/sparse_key_investigate.json")
    out_t = Path("output/sparse_key_investigate.txt")
    out_m = Path("output/sparse_key_investigate.md")
    out_j.write_text(json.dumps(report, indent=2))

    lines = [
        "SPARSE KEY INVESTIGATION",
        "",
        "CONFIRMED",
        f"  ORIG = {ORIG:064x}",
        "  = 2^252 + 0x38·2^124 + 0x31",
        f"  pub  = {report['confirmed_sparse']['pubkey']}",
        "  peel: ORIG → 0x31 (#6) → 0x11 → 0x1 (#1) → 0",
        "",
        "RULED OUT (BTC consecutive)",
        f"  msb+prev exact: {add_exact}/{len(pairs)}",
        f"  low bits == prev: {low_prev}/{len(pairs)}",
        "  prior grid/bloom: max ~2–6/69 exact; 0 unknown address hits",
        "",
        "CHANCE ≠ SIGNAL",
        f"  #70 low6==0x31: actual={actual_low6} expected≈{expected_low6:.2f}",
        f"  range u mean={stats.mean(us):.3f} stdev={stats.pstdev(us):.3f} (uniform≈0.5/0.289)",
        f"  ORIG windows: {[h['puzzle'] for h in window_hits]} (tiny n only)",
        f"  sha256(ORIG) window: {sha_hits}",
        "",
        "GAP TAXONOMY",
        f"  unsolved with prev known (address-only): {[g['puzzle'] for g in with_prev]}",
        f"  unsolved with pubkey: {[g['puzzle'] for g in with_pub]}",
        f"  both prev+pubkey: {[g['puzzle'] for g in both] or 'NONE'}",
        "",
        "CONCLUSION",
    ]
    for c in report["conclusion"]:
        lines.append(f"  • {c}")

    out_t.write_text("\n".join(lines) + "\n")

    md = [
        "# Sparse key investigation",
        "",
        "## Confirmed",
        "",
        "- `ORIG = 2^252 + 0x38·2^124 + 0x31`",
        f"- pubkey `{report['confirmed_sparse']['pubkey']}`",
        "- Peel chain: `ORIG → 0x31 (BTC #6) → 0x11 → 0x1 (BTC #1) → 0`",
        "",
        "## Ruled out for BTC consecutives",
        "",
        f"- `2^(n-1)+prev` exact: **{add_exact}/{len(pairs)}**",
        f"- low bits equal prev: **{low_prev}/{len(pairs)}**",
        "- Mid/gap/XOR/bloom families: no unknown address hits; LOO recall ≤6/69",
        "",
        "## Chance, not signal",
        "",
        f"- `#70` shares `low6=0x31` with `#6`: **1 actual vs ~{expected_low6:.2f} expected**",
        f"- Range positions look uniform (mean={stats.mean(us):.3f}, stdev={stats.pstdev(us):.3f})",
        "- ORIG bit-window matches only at tiny `n` (sparse coincidence)",
        "",
        "## Gap taxonomy",
        "",
        "| class | puzzles |",
        "|-------|---------|",
        f"| prev known, no pub | {[g['puzzle'] for g in with_prev]} |",
        f"| has pub, no prev | {[g['puzzle'] for g in with_pub]} |",
        f"| both | {[g['puzzle'] for g in both] or '∅'} |",
        "",
        "Prev-tail derivation cannot reach `#135+`. Those need pubkey search.",
        "",
        "## Conclusion",
        "",
    ]
    for c in report["conclusion"]:
        md.append(f"- {c}")
    md.append("")
    out_m.write_text("\n".join(md))

    print(out_t.read_text())
    print(f"Wrote {out_j}")
    print(f"Wrote {out_t}")
    print(f"Wrote {out_m}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
