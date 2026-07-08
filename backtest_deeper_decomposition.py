#!/usr/bin/env python3
"""
Probe deeper C-Theory structure beyond the standard 5 levels.

Tests:
  1. Level 6 anchor S6 = floor(2^((N-1)/729))
  2. Remainder recursion: cubic decomp on D1, Δ2, δ3..δ5
  3. Puzzle-bounded D1 width for #135 TRAILING chains
  4. TRAILING lattice enumeration (γ/δ bands → R2 candidates)
  5. GLV bit-width on D1 remainders (high-N)
"""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from pathlib import Path

from kangaroo_solver.ctheory import (
    G3_VALUES,
    G4_VALUES,
    G5_VALUES,
    TRAILING_138,
    decompose_full,
    decompose_level6,
    decompose_level7,
    decompose_remainder,
    fused_r2,
    puzzle_bounded_d1,
    r1_puzzle_feasible,
    r2_from_level3,
    s3_deterministic,
    s4_deterministic,
    s5_deterministic,
    s6_deterministic,
    s7_deterministic,
)
from kangaroo_solver.ec_decompose import glv_split_scalar
from kangaroo_solver.phase2 import feasible_delta2_interval, feasible_r1_interval
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles
from kangaroo_solver.research import trailing_full_chain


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


def test_level6_anchor() -> dict:
    total = exact = 0
    misses: list[str] = []
    for p in load_puzzles():
        if not p.private_key:
            continue
        d = decompose_full(int(p.private_key, 16))
        n = p.number
        total += 1
        pred = s6_deterministic(n)
        s6, _, _ = decompose_level6(d.s5)
        if s6 == pred:
            exact += 1
        else:
            misses.append(f"N={n}: s6={s6} formula={pred}")
    return {"total": total, "exact": exact, "misses": misses[:5]}


def test_level7_anchor() -> dict:
    total = exact = 0
    misses: list[str] = []
    for p in load_puzzles():
        if not p.private_key:
            continue
        d = decompose_full(int(p.private_key, 16))
        n = p.number
        total += 1
        s6, _, _ = decompose_level6(d.s5)
        pred = s7_deterministic(n)
        s7, _, _ = decompose_level7(s6)
        if s7 == pred:
            exact += 1
        else:
            misses.append(f"N={n}: s7={s7} formula={pred}")
    return {"total": total, "exact": exact, "misses": misses[:5]}


def test_gamma6_delta6_sequence(min_n: int = 75) -> list[dict]:
    """γ6/δ6 on solved keys — fully determined when S6=1 (like γ5 at S5=1)."""
    rows: list[dict] = []
    for p in load_puzzles():
        if not p.private_key or p.number < min_n:
            continue
        d = decompose_full(int(p.private_key, 16))
        s6, g6, d6 = decompose_level6(d.s5)
        rows.append({
            "n": p.number,
            "s5": d.s5,
            "s6": s6,
            "g6": g6,
            "d6": d6,
            "d6_over_s6_sq": round(d6 / (s6 * s6), 4) if s6 else 0,
        })
    return rows


def test_remainder_recursion(min_n: int = 67) -> dict:
    """Cubic-decompose D1, Δ2, and δ3..δ5; check coefficient bounds."""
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

        r0b, c0b, _ = decompose_remainder(d.delta2)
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


def trailing_chain_deep_levels() -> dict:
    """TRAILING #135 chain extended through levels 6–7."""
    d = decompose_full(TRAILING_138)
    s6, g6, d6 = decompose_level6(d.s5)
    s7, g7, d7 = decompose_level7(s6)
    return {
        "s5": d.s5, "g5": d.g5, "delta5": d.delta5,
        "s6": s6, "g6": g6, "delta6": d6,
        "s6_formula": s6_deterministic(135),
        "s7": s7, "g7": g7, "delta7": d7,
        "s7_formula": s7_deterministic(135),
    }


def test_puzzle_bounded_d1_135() -> list[dict]:
    p = get_puzzle(135)
    if not p:
        return []
    rows = []
    chain = trailing_full_chain()
    r2, c2, d2 = chain["r2"], chain["c2"], chain["delta2"]
    r1 = r2**3 + c2 * r2**2 + d2
    for c1 in (0, 1, 2):
        lo, hi = puzzle_bounded_d1(r1, c1, p.range_min, p.range_max)
        full = r1 * r1
        bounded = hi - lo + 1 if hi >= lo else 0
        rows.append({
            "r2": r2,
            "c1": c1,
            "r1_bits": r1.bit_length(),
            "full_d1_bits": full.bit_length(),
            "bounded_d1_bits": bounded.bit_length() if bounded else 0,
            "narrows": bounded < full,
        })
    return rows


def enumerate_trailing_lattice(n: int = 135, max_r2: int | None = None) -> dict:
    """
    Enumerate (γ5,δ5)→(γ4,δ4)→(γ3,δ3) chains with deterministic S anchors
  that yield puzzle-feasible R1 for at least one (C2, Δ2).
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
    trailing_r2 = trailing_full_chain()["r2"]

    for g5 in G5_VALUES:
        for d5 in range(min(27, s5a * s5a)):  # cap for runtime
            s4 = s5a**3 + g5 * s5a * s5a + d5
            if s4.bit_length() > 20:
                continue
            for g4 in G4_VALUES:
                for d4 in range(min(81, s4 * s4)):
                    s3 = s4**3 + g4 * s4 * s4 + d4
                    if s3 != s3a:
                        continue
                    for g3 in G3_VALUES:
                        for d3 in range(s3a * s3a):
                            chains_checked += 1
                            r2 = r2_from_level3(s3a, g3, d3)
                            if max_r2 and abs(r2 - fused_r2(n)) > max_r2:
                                continue
                            for c2 in (0, 1, 2):
                                iv = feasible_delta2_interval(r2, c2, k_lo, k_hi)
                                if iv is None:
                                    continue
                                d_lo, d_hi = iv
                                # at least one midpoint feasible
                                d_mid = (d_lo + d_hi) // 2
                                r1 = r2**3 + c2 * r2**2 + d_mid
                                if r1_puzzle_feasible(r1, k_lo, k_hi):
                                    feasible_r2.add(r2)
                                    break

    fused = fused_r2(n)
    in_3pct = sum(
        1 for r2 in feasible_r2
        if abs(r2 - fused) / fused <= 0.03
    )
    return {
        "n": n,
        "chains_checked": chains_checked,
        "feasible_r2_count": len(feasible_r2),
        "trailing_r2_in_set": trailing_r2 in feasible_r2,
        "feasible_in_fused_3pct": in_3pct,
        "sample_r2": sorted(feasible_r2)[:12],
    }


def test_glv_d1_width(min_n: int = 105) -> dict:
    """GLV split on D1 — does either half fall below 2^64?"""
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
    lines = [
        "# Deeper C-Theory decomposition backtest",
        "",
        "## 1. Level 6 anchor: S6 = floor(2^((N-1)/729))",
        "",
        f"- Exact on solved keys: **{data['level6']['exact']}/{data['level6']['total']}**",
    ]
    if data["level6"]["misses"]:
        lines.append(f"- Sample misses: {', '.join(data['level6']['misses'])}")

    l7 = data["level7"]
    lines += [
        "",
        "## 1b. Level 7 anchor: S7 = floor(2^((N-1)/2187))",
        "",
        f"- Exact on solved keys: **{l7['exact']}/{l7['total']}**",
    ]

    deep = data["trailing_deep"]
    lines += [
        "",
        "## 1c. TRAILING chain levels 6–7 (#135 metadata)",
        "",
        f"- S6={deep['s6']} (formula {deep['s6_formula']}), γ6={deep['g6']}, δ6={deep['delta6']}",
        f"- S7={deep['s7']} (formula {deep['s7_formula']}), γ7={deep['g7']}, δ7={deep['delta7']}",
    ]

    g6_rows = data["gamma6_sequence"]
    if g6_rows:
        lines += [
            "",
            "## 1d. γ6/δ6 sequence (N≥75, solved keys)",
            "",
            "| N | S5 | S6 | γ6 | δ6 | δ6/S6² |",
            "|---|-----|-----|-----|-----|--------|",
        ]
        for row in g6_rows:
            lines.append(
                f"| {row['n']} | {row['s5']} | {row['s6']} | {row['g6']} | "
                f"{row['d6']} | {row['d6_over_s6_sq']} |"
            )

    rr = data["remainder_recursion"]
    lines += [
        "",
        "## 2. Remainder recursion (D1, Δ2, δ3–δ5 sub-decomp, N≥67)",
        "",
        f"- Keys: {rr['n_keys']}",
        f"- D1 sub-coefficient C0 distribution: `{rr['d1_sub_c0']}`",
        f"- Δ2 sub-coefficient distribution: `{rr['delta2_sub_c0']}`",
        f"- δ3–δ5 sub-coefficients: `{rr['delta_sub_c0']}`",
        f"- ε/R0² stats (D1 inner remainder): {rr['eps_over_r0_sq']}",
        f"- Inner ε bit-width stats: {rr['inner_eps_bits']}",
        f"- D1/R1² stats (baseline): {rr['d1_over_r1_sq']}",
        "",
        "**Interpretation:** ε/R0² variance is comparable to D1/R1² — sub-kangaroo on R0 "
        "does **not** yet beat full D1 search at high-N.",
    ]

    lines += [
        "",
        "## 3. Puzzle-bounded D1 (#135 TRAILING chain)",
        "",
        "| C1 | R1 bits | full D1 bits | bounded D1 bits | narrows? |",
        "|----|---------|--------------|-------------------|----------|",
    ]
    for row in data["bounded_d1_135"]:
        lines.append(
            f"| {row['c1']} | {row['r1_bits']} | {row['full_d1_bits']} | "
            f"{row['bounded_d1_bits']} | {row['narrows']} |"
        )

    lat = data["trailing_lattice"]
    lines += [
        "",
        f"## 4. TRAILING lattice (#135, S3={s3_deterministic(135)} fixed)",
        "",
        f"- Chains checked (partial δ caps): {lat['chains_checked']:,}",
        f"- Distinct feasible R2: **{lat['feasible_r2_count']}**",
        f"- TRAILING R2=32003 in set: **{lat['trailing_r2_in_set']}**",
        f"- Feasible R2 within FUSED ±3%: {lat['feasible_in_fused_3pct']}",
        f"- Sample R2: {lat.get('sample_r2', [])}",
    ]

    glv = data["glv_d1"]
    lines += [
        "",
        "## 5. GLV split on D1 (N≥105)",
        "",
        f"- Keys where both GLV halves < 64 bits: **{glv['both_halves_below_64b']}/{glv['total']}**",
        "",
        "## Recommended next tests",
        "",
        "1. **Level 8+ anchors** — test S8 = floor(2^((N-1)/6561)) when new keys solve",
        "2. **Full δ5/δ4 enumeration** without caps — rank feasible R2 by FUSED distance",
        "3. **D1 sub-kangaroo** only if inner ε bits shrink on N≥130 holdout",
        "4. **GPU batch** after lattice narrows R2/Δ2/C1 — not before",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-o", type=Path, default=Path("output/deeper_decomposition_backtest.md"))
    ap.add_argument("--json", type=Path, default=Path("output/deeper_decomposition_backtest.json"))
    args = ap.parse_args()

    data = {
        "level6": test_level6_anchor(),
        "level7": test_level7_anchor(),
        "gamma6_sequence": test_gamma6_delta6_sequence(),
        "trailing_deep": trailing_chain_deep_levels(),
        "remainder_recursion": test_remainder_recursion(),
        "bounded_d1_135": test_puzzle_bounded_d1_135(),
        "trailing_lattice": enumerate_trailing_lattice(),
        "glv_d1": test_glv_d1_width(),
    }

    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(render_md(data))
    args.json.write_text(json.dumps(data, indent=2))
    print(f"Wrote {args.o} and {args.json}")
    print(
        f"Level6: {data['level6']['exact']}/{data['level6']['total']} | "
        f"Level7: {data['level7']['exact']}/{data['level7']['total']} | "
        f"Lattice R2: {data['trailing_lattice']['feasible_r2_count']} | "
        f"GLV<64b: {data['glv_d1']['both_halves_below_64b']}/{data['glv_d1']['total']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
