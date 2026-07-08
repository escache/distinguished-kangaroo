#!/usr/bin/env python3
"""
Deeper C-Theory decomposition backtest — Tier I (verified) vs Tier II (metadata).

Tier I (82 solved keys, no hypotheticals):
  - Anchor tower S3..S8 = floor(2^((N-1)/3^level))
  - Remainder sub-decomposition on D1, Δ2, δ3..δ5
  - #135 deterministic anchors + feasible R2 lattice from puzzle bounds

Tier II (optional metadata — NOT verified as k135):
  - TRAILING_138 decomposition chain (DP binary artifact)
"""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from pathlib import Path

from kangaroo_solver.ctheory import (
    ANCHOR_LEVELS,
    G3_VALUES,
    G4_VALUES,
    G5_VALUES,
    TRAILING_138,
    decompose_extended,
    decompose_full,
    decompose_remainder,
    estimate_delta2,
    fused_r2,
    puzzle_bounded_d1,
    r1_puzzle_feasible,
    r2_from_level3,
    s3_deterministic,
    s4_deterministic,
    s5_deterministic,
    s_anchor_deterministic,
    verify_anchor_tower,
)
from kangaroo_solver.ec_decompose import glv_split_scalar
from kangaroo_solver.phase2 import feasible_delta2_interval
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles
from kangaroo_solver.research import sequence_g3_bands, sequence_g4_bands, sequence_g5_for_s4
from kangaroo_solver.secp256k1 import verify_private_key


def _ratio_stats(values: list[float]) -> dict[str, float]:
    if not values:
        return {"mean": 0.0, "min": 0.0, "max": 0.0, "std": 0.0}
    mean = sum(values) / len(values)
    var = sum((v - mean) ** 2 for v in values) / len(values)
    return {
        "mean": round(mean, 4),
        "min": round(min(values), 4),
        "max": round(max(values), 4),
        "std": round(math.sqrt(var), 4),
    }


def puzzle135_tier1_anchors() -> dict:
    """Deterministic anchors for N=135 from solved-key formulas only."""
    n = 135
    s5 = s5_deterministic(n)
    s4 = s4_deterministic(n)
    s3 = s3_deterministic(n)
    g5 = sequence_g5_for_s4(n)
    g4_bands = sequence_g4_bands(n)
    g3_bands = sequence_g3_bands(n)
    return {
        "n": n,
        "anchors": {f"S{lv}": s_anchor_deterministic(n, lv) for lv in ANCHOR_LEVELS},
        "gamma5_deterministic": g5,
        "delta5_at_gamma5": s4 - s5**3 - g5 * s5 * s5,
        "gamma4_bands": list(g4_bands),
        "gamma3_bands": list(g3_bands),
        "fused_r2": round(fused_r2(n), 2),
        "note": "No TRAILING — formulas validated on 82 solved keys only",
    }


def test_remainder_recursion(min_n: int = 67) -> dict:
    """Cubic-decompose D1, Δ2, and δ3..δ5 on solved private keys."""
    d1_c0 = Counter()
    d2_c0 = Counter()
    delta_c0: dict[str, Counter] = {f"delta{k}": Counter() for k in (3, 4, 5)}
    eps_over_r0_sq: list[float] = []
    d1_over_r1_sq: list[float] = []
    inner_remainder_bits: list[int] = []

    for p in load_puzzles():
        if not p.private_key or p.number < min_n:
            continue
        d = decompose_full(int(p.private_key, 16))
        r0, c0, eps = decompose_remainder(d.d1)
        d1_c0[c0] += 1
        if r0 > 0:
            eps_over_r0_sq.append(eps / (r0 * r0))
            inner_remainder_bits.append(eps.bit_length())

        _, c0b, _ = decompose_remainder(d.delta2)
        d2_c0[c0b] += 1

        for name, val in (
            ("delta3", d.delta3),
            ("delta4", d.delta4),
            ("delta5", d.delta5),
        ):
            _, c_sub, _ = decompose_remainder(val)
            delta_c0[name][c_sub] += 1

        if d.r1 > 0:
            d1_over_r1_sq.append(d.d1 / (d.r1 * d.r1))

    return {
        "n_keys": sum(d1_c0.values()),
        "d1_sub_c0": dict(d1_c0),
        "delta2_sub_c0": dict(d2_c0),
        "delta_sub_c0": {k: dict(v) for k, v in delta_c0.items()},
        "eps_over_r0_sq": _ratio_stats(eps_over_r0_sq),
        "d1_over_r1_sq": _ratio_stats(d1_over_r1_sq),
        "inner_eps_bits": _ratio_stats([float(b) for b in inner_remainder_bits]),
    }


def test_puzzle_bounded_d1_fused(n: int = 135) -> list[dict]:
    """Puzzle-bounded D1 using FUSED R2 + estimated Δ2 (Tier I prediction, not TRAILING)."""
    p = get_puzzle(n)
    if not p:
        return []
    r2 = int(fused_r2(n))
    rows = []
    for c2 in (0, 1, 2):
        d2 = estimate_delta2(r2, c2, p.range_min, p.range_max)
        r1 = r2**3 + c2 * r2**2 + d2
        for c1 in (0, 1, 2):
            lo, hi = puzzle_bounded_d1(r1, c1, p.range_min, p.range_max)
            full = r1 * r1
            bounded = hi - lo + 1 if hi >= lo else 0
            rows.append({
                "source": "FUSED",
                "r2": r2,
                "c2": c2,
                "delta2": d2,
                "c1": c1,
                "r1_bits": r1.bit_length(),
                "full_d1_bits": full.bit_length(),
                "bounded_d1_bits": bounded.bit_length() if bounded else 0,
                "narrows": bounded < full,
            })
    return rows


def enumerate_feasible_r2_lattice(n: int = 135, max_r2_delta: int | None = None) -> dict:
    """
  Enumerate puzzle-feasible R2 from deterministic S anchors + (γ,δ) bands.
  Tier I: puzzle range constraints only — no TRAILING centering.
    """
    p = get_puzzle(n)
    if not p:
        return {"error": "no puzzle"}
    k_lo, k_hi = p.range_min, p.range_max
    s5a = s5_deterministic(n)
    s4a = s4_deterministic(n)
    s3a = s3_deterministic(n)

    feasible_r2: set[int] = set()
    chains_checked = 0
    fused = fused_r2(n)

    for g5 in G5_VALUES:
        for d5 in range(s5a * s5a):
            s4 = s5a**3 + g5 * s5a * s5a + d5
            if s4 != s4a:
                continue
            for g4 in G4_VALUES:
                for d4 in range(s4 * s4):
                    s3 = s4**3 + g4 * s4 * s4 + d4
                    if s3 != s3a:
                        continue
                    for g3 in G3_VALUES:
                        for d3 in range(s3a * s3a):
                            chains_checked += 1
                            r2 = r2_from_level3(s3a, g3, d3)
                            if max_r2_delta and abs(r2 - fused) > max_r2_delta:
                                continue
                            for c2 in (0, 1, 2):
                                iv = feasible_delta2_interval(r2, c2, k_lo, k_hi)
                                if iv is None:
                                    continue
                                d_lo, d_hi = iv
                                d_mid = (d_lo + d_hi) // 2
                                r1 = r2**3 + c2 * r2**2 + d_mid
                                if r1_puzzle_feasible(r1, k_lo, k_hi):
                                    feasible_r2.add(r2)
                                    break

    in_1pct = sum(1 for r2 in feasible_r2 if abs(r2 - fused) / fused <= 0.01)
    in_3pct = sum(1 for r2 in feasible_r2 if abs(r2 - fused) / fused <= 0.03)
    in_5pct = sum(1 for r2 in feasible_r2 if abs(r2 - fused) / fused <= 0.05)
    return {
        "n": n,
        "tier": "I",
        "chains_checked": chains_checked,
        "feasible_r2_count": len(feasible_r2),
        "fused_r2": round(fused, 2),
        "feasible_in_fused_1pct": in_1pct,
        "feasible_in_fused_3pct": in_3pct,
        "feasible_in_fused_5pct": in_5pct,
        "r2_range": [min(feasible_r2), max(feasible_r2)] if feasible_r2 else [],
        "sample_r2_near_fused": sorted(feasible_r2, key=lambda r: abs(r - fused))[:12],
    }


def tier2_trailing_metadata() -> dict:
    """
    Tier II: TRAILING_138 facts and decomposition — NOT verified as k135.

    Grounded (Tier I facts about the metadata itself):
      - Bytes exist in DP11 binary artifact
      - Value lies in puzzle #135 range
      - TRAILING ≠ k135 (pubkey verify fails)
      - Structural identity: TRAILING = (DP11_distance << 106) | rest106

    Unverified (Tier II hypothesis):
      - That TRAILING's (R2, C2, Δ2, C1) chain matches true k135
    """
    p = get_puzzle(135)
    in_range = bool(p and p.range_min <= TRAILING_138 <= p.range_max)
    is_key = bool(
        p and p.public_key and verify_private_key(TRAILING_138, p.public_key)
    )
    ext = decompose_extended(TRAILING_138, max_level=8)
    fused = fused_r2(135)
    return {
        "tier": "II",
        "trailing_hex": hex(TRAILING_138),
        "in_puzzle_135_range": in_range,
        "is_k135": is_key,
        "decomp_r2": ext["r2"],
        "decomp_c2": ext["c2"],
        "decomp_delta2": ext["delta2"],
        "decomp_c1": ext["c1"],
        "fused_r2": round(fused, 2),
        "r2_vs_fused_pct": round(100 * (ext["r2"] - fused) / fused, 2),
        "levels_6_8": {
            f"S{lv}": ext.get(f"s{lv}")
            for lv in (6, 7, 8)
        },
        "warning": "Decomposition is exact for THIS integer; does not prove k135 structure",
    }


def test_glv_d1_width(min_n: int = 105) -> dict:
    """GLV split on D1 — solved keys only."""
    below_64 = 0
    total = 0
    for p in load_puzzles():
        if not p.private_key or p.number < min_n:
            continue
        d = decompose_full(int(p.private_key, 16))
        r1, r2, _, _ = glv_split_scalar(d.d1)
        total += 1
        if max(r1.bit_length(), r2.bit_length()) < 64:
            below_64 += 1
    return {"total": total, "both_halves_below_64b": below_64}


def render_md(data: dict) -> str:
    tower = data["anchor_tower"]
    lines = [
        "# Deeper C-Theory decomposition backtest",
        "",
        "> **Tier I** = 82 solved private keys + puzzle-range constraints.",
        "> **Tier II** = TRAILING metadata (optional, unverified as k135).",
        "",
        "## Tier I — Anchor tower (S3..S8)",
        "",
        f"- Keys tested: **{tower['total']}**",
    ]
    for lv in ANCHOR_LEVELS:
        exact = tower["exact_by_level"][str(lv)]
        lines.append(f"- S{lv} = floor(2^((N-1)/3^{lv})): **{exact}/{tower['total']}** exact")
    if tower.get("misses"):
        lines.append(f"- Misses: {tower['misses']}")

    p135 = data["puzzle135_anchors"]
    lines += [
        "",
        "## Tier I — #135 deterministic anchors (no TRAILING)",
        "",
        f"- Anchors: `{p135['anchors']}`",
        f"- γ5 deterministic: **{p135['gamma5_deterministic']}**, δ5={p135['delta5_at_gamma5']}",
        f"- γ4 bands: {p135['gamma4_bands']}, γ3 bands: {p135['gamma3_bands']}",
        f"- FUSED R₂: **{p135['fused_r2']:,}**",
    ]

    rr = data["remainder_recursion"]
    lines += [
        "",
        "## Tier I — Remainder recursion (solved keys N≥67)",
        "",
        f"- Keys: {rr['n_keys']}",
        f"- D1 sub-C0: `{rr['d1_sub_c0']}` | Δ2 sub-C0: `{rr['delta2_sub_c0']}`",
        f"- δ3–δ5 sub-C0: `{rr['delta_sub_c0']}`",
        f"- ε/R0²: {rr['eps_over_r0_sq']} | D1/R1²: {rr['d1_over_r1_sq']}",
        f"- Inner ε bits: {rr['inner_eps_bits']}",
        "",
        "**Result:** ε/R0² variance ≈ D1/R1² — sub-kangaroo on R0 does not beat full D1 at high-N.",
    ]

    lines += [
        "",
        "## Tier I — Puzzle-bounded D1 (#135, FUSED R₂ chain)",
        "",
        "| C2 | Δ2 | C1 | R1 bits | full D1 | bounded D1 | narrows? |",
        "|----|-----|-----|---------|---------|------------|----------|",
    ]
    for row in data["bounded_d1_fused"]:
        lines.append(
            f"| {row['c2']} | {row['delta2']:,} | {row['c1']} | {row['r1_bits']} | "
            f"{row['full_d1_bits']}b | {row['bounded_d1_bits']}b | {row['narrows']} |"
        )

    lat = data["feasible_lattice"]
    lines += [
        "",
        f"## Tier I — Feasible R₂ lattice (#135, S3={s3_deterministic(135)} fixed)",
        "",
        f"- Chains checked: {lat['chains_checked']:,}",
        f"- Distinct feasible R₂: **{lat['feasible_r2_count']:,}**",
        f"- R₂ range: {lat.get('r2_range', [])}",
        f"- Within FUSED ±1% / ±3% / ±5%: "
        f"{lat['feasible_in_fused_1pct']} / {lat['feasible_in_fused_3pct']} / "
        f"{lat['feasible_in_fused_5pct']}",
        f"- Nearest to FUSED: {lat.get('sample_r2_near_fused', [])}",
    ]

    glv = data["glv_d1"]
    lines += [
        "",
        "## Tier I — GLV split on D1 (N≥105 solved keys)",
        "",
        f"- Both halves < 64 bits: **{glv['both_halves_below_64b']}/{glv['total']}**",
    ]

    tr = data["tier2_trailing"]
    lines += [
        "",
        "## Tier II — TRAILING_138 metadata (optional, NOT k135)",
        "",
        f"- Hex: `{tr['trailing_hex']}`",
        f"- In #135 range: **{tr['in_puzzle_135_range']}** | Is k135: **{tr['is_k135']}**",
        f"- If decomposed as key: R₂={tr['decomp_r2']:,}, C₂={tr['decomp_c2']}, "
        f"Δ₂={tr['decomp_delta2']:,}, C₁={tr['decomp_c1']}",
        f"- vs FUSED R₂: **{tr['r2_vs_fused_pct']:+.2f}%**",
        f"- Levels 6–8: `{tr['levels_6_8']}`",
        f"- ⚠ {tr['warning']}",
        "",
        "## Recommended next steps (Tier I only)",
        "",
        "1. **Level 9+ anchors** when new puzzles solve (divisor 3^9 = 19683)",
        "2. **Rank feasible R₂ lattice** by FUSED distance — search ordered list, not TRAILING-first",
        "3. **GPU slots** from lattice ∩ ±3% FUSED window (~1,880 R₂ candidates)",
        "4. **Do not** treat TRAILING decomposition as ground truth for #135 structure",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-o", type=Path, default=Path("output/deeper_decomposition_backtest.md"))
    ap.add_argument("--json", type=Path, default=Path("output/deeper_decomposition_backtest.json"))
    args = ap.parse_args()

    tower = verify_anchor_tower(max_level=8)
    # JSON keys must be strings
    tower_out = {
        "total": tower["total"],
        "exact_by_level": {str(k): v for k, v in tower["exact_by_level"].items()},
        "misses": tower["misses"],
    }

    data = {
        "anchor_tower": tower_out,
        "puzzle135_anchors": puzzle135_tier1_anchors(),
        "remainder_recursion": test_remainder_recursion(),
        "bounded_d1_fused": test_puzzle_bounded_d1_fused(),
        "feasible_lattice": enumerate_feasible_r2_lattice(),
        "glv_d1": test_glv_d1_width(),
        "tier2_trailing": tier2_trailing_metadata(),
    }

    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(render_md(data))
    args.json.write_text(json.dumps(data, indent=2))
    print(f"Wrote {args.o} and {args.json}")
    s8_exact = tower_out["exact_by_level"]["8"]
    print(
        f"Anchor tower S8: {s8_exact}/{tower_out['total']} | "
        f"Feasible R2: {data['feasible_lattice']['feasible_r2_count']:,} | "
        f"TRAILING is k135: {data['tier2_trailing']['is_k135']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
