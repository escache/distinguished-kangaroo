"""Held-out ninth-root predictor vs puzzle-interval midpoint baseline.

R2 = floor(cbrt(cbrt(k))) = floor(k**(1/9)). A +/-pct R2 band [lo, hi]
covers the exact scalar interval [lo**9, (hi+1)**9-1] intersected with
the puzzle range.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import kangaroo_solver.ctheory as ct
from kangaroo_solver.ctheory import decompose_full, fused_r2, int_cbrt
from kangaroo_solver.puzzle_db import load_puzzles


def ninth_root(k: int) -> int:
    return int_cbrt(int_cbrt(k))


def window_from_pred(pred: float, pct: float) -> tuple[int, int, int]:
    half = max(2, int(pred * pct))
    lo = max(1, int(pred) - half)
    hi = int(pred) + half
    return int(pred), lo, hi


def scalar_interval(lo: int, hi: int, k_lo: int, k_hi: int) -> tuple[int, int, int, float]:
    a = max(k_lo, lo**9)
    b = min(k_hi, (hi + 1) ** 9 - 1)
    width = max(0, b - a + 1)
    mass = width / (k_hi - k_lo + 1)
    return a, b, width, mass


def linreg_from_pairs(pairs: list[tuple[int, int]], n: int) -> float:
    assert len(pairs) >= 2
    xs = [p[0] for p in pairs]
    ys = [math.log2(p[1]) for p in pairs]
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    denom = sum((x - mx) ** 2 for x in xs)
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / denom
    return 2 ** (my + slope * (n - mx))


def main() -> None:
    puzzles = load_puzzles()
    solved = []
    for p in puzzles:
        if not p.private_key:
            continue
        k = int(p.private_key, 16)
        d = decompose_full(k)
        r2 = ninth_root(k)
        assert r2 == d.r2
        solved.append((p, k, r2))

    high = [(p, k, r2) for p, k, r2 in solved if p.number >= 95]
    training_pool = [(p.number, r2) for p, k, r2 in solved if p.number >= 67]

    rows = []
    original_linreg = ct.r2_linreg
    original_cache = ct._solved_r2_cache

    try:
        for p, k, r2_true in high:
            k_lo, k_hi = p.range_min, p.range_max
            k_mid = (k_lo + k_hi) // 2
            r2_mid = ninth_root(k_mid)
            r2_geo = 2 ** ((p.number - 1) / 9)
            r2_arith_bounds = (ninth_root(k_lo) + ninth_root(k_hi)) / 2

            # Production fused (global linreg includes later keys / #135).
            prod = fused_r2(p.number)

            # Past-only: keys with N < target only. Local already does this;
            # gaps already use n-gap; replace the leaked global linreg.
            past_pairs = [(n, r) for n, r in training_pool if n < p.number]
            past_cache = {n: r for n, r in past_pairs}

            def past_linreg(n, _pairs=past_pairs):
                return linreg_from_pairs(_pairs, n)

            ct.r2_linreg = past_linreg
            ct._SOLVED_R2_CACHE = past_cache
            past_fused = fused_r2(p.number)

            # Full LOO: all other solved N>=67 except the target.
            loo_pairs = [(n, r) for n, r in training_pool if n != p.number]
            loo_cache = {n: r for n, r in loo_pairs}

            def loo_linreg(n, _pairs=loo_pairs):
                return linreg_from_pairs(_pairs, n)

            ct.r2_linreg = loo_linreg
            ct._SOLVED_R2_CACHE = loo_cache
            loo_fused = fused_r2(p.number)

            ct.r2_linreg = original_linreg
            ct._SOLVED_R2_CACHE = None

            predictors = {
                "midpoint_ninth": float(r2_mid),
                "range_geo_ninth": r2_geo,
                "bounds_arith_ninth": r2_arith_bounds,
                "fused_production": prod,
                "fused_past_only": past_fused,
                "fused_loo": loo_fused,
            }

            r2_lo_feas = ninth_root(k_lo)
            r2_hi_feas = ninth_root(k_hi)
            rec = {
                "n": p.number,
                "k_hex": hex(k),
                "r2_true": r2_true,
                "r2_feasible": [r2_lo_feas, r2_hi_feas],
                "r2_feasible_span_pct": (r2_hi_feas - r2_lo_feas) / ((r2_lo_feas + r2_hi_feas) / 2) * 100,
                "k_mid": k_mid,
                "predictors": {},
            }
            for name, pred in predictors.items():
                rel = (pred - r2_true) / r2_true
                _, lo, hi = window_from_pred(pred, 0.02)
                a, b, width, mass = scalar_interval(lo, hi, k_lo, k_hi)
                rec["predictors"][name] = {
                    "pred": pred,
                    "rel_err": rel,
                    "abs_rel_err": abs(rel),
                    "hit_2pct": lo <= r2_true <= hi,
                    "r2_lo": lo,
                    "r2_hi": hi,
                    "r2_width": hi - lo + 1,
                    "scalar_lo": a,
                    "scalar_hi": b,
                    "scalar_width": width,
                    "scalar_mass": mass,
                    "scalar_bits": math.log2(width) if width else None,
                    "puzzle_bits": math.log2(k_hi - k_lo + 1),
                }
            rec["beats_midpoint_past"] = (
                rec["predictors"]["fused_past_only"]["abs_rel_err"]
                < rec["predictors"]["midpoint_ninth"]["abs_rel_err"]
            )
            rec["beats_midpoint_loo"] = (
                rec["predictors"]["fused_loo"]["abs_rel_err"]
                < rec["predictors"]["midpoint_ninth"]["abs_rel_err"]
            )
            rec["beats_midpoint_production"] = (
                rec["predictors"]["fused_production"]["abs_rel_err"]
                < rec["predictors"]["midpoint_ninth"]["abs_rel_err"]
            )
            rows.append(rec)
    finally:
        ct.r2_linreg = original_linreg
        ct._SOLVED_R2_CACHE = None

    # #140 operational width (pubkey known, key unknown)
    p140 = next(p for p in puzzles if p.number == 140)
    past_pairs_140 = [(n, r) for n, r in training_pool if n < 140]
    ct.r2_linreg = lambda n, _pairs=past_pairs_140: linreg_from_pairs(_pairs, n)
    ct._SOLVED_R2_CACHE = {n: r for n, r in past_pairs_140}
    fused140_past = fused_r2(140)
    ct.r2_linreg = original_linreg
    ct._SOLVED_R2_CACHE = None
    fused140_prod = fused_r2(140)
    k_mid140 = (p140.range_min + p140.range_max) // 2
    mid140 = ninth_root(k_mid140)
    pred140 = {}
    for name, pred in (
        ("midpoint_ninth", float(mid140)),
        ("fused_production", fused140_prod),
        ("fused_past_only", fused140_past),
    ):
        _, lo, hi = window_from_pred(pred, 0.02)
        a, b, width, mass = scalar_interval(lo, hi, p140.range_min, p140.range_max)
        pred140[name] = {
            "pred": pred,
            "r2_lo": lo,
            "r2_hi": hi,
            "r2_width": hi - lo + 1,
            "scalar_width": width,
            "scalar_mass": mass,
            "scalar_bits": math.log2(width) if width else None,
            "puzzle_bits": math.log2(p140.range_max - p140.range_min + 1),
        }

    def summarize(name: str) -> dict:
        abs_errs = [r["predictors"][name]["abs_rel_err"] for r in rows]
        hits = sum(r["predictors"][name]["hit_2pct"] for r in rows)
        masses = [r["predictors"][name]["scalar_mass"] for r in rows]
        return {
            "hits_2pct": hits,
            "n": len(rows),
            "mean_abs_rel_err": sum(abs_errs) / len(abs_errs),
            "max_abs_rel_err": max(abs_errs),
            "mean_scalar_mass": sum(masses) / len(masses),
            "min_scalar_mass": min(masses),
            "max_scalar_mass": max(masses),
            "mean_expected_hits": sum(masses),
        }

    result = {
        "n_solved_high": [r["n"] for r in rows],
        "summary": {name: summarize(name) for name in rows[0]["predictors"]},
        "beats_midpoint_counts": {
            "production": sum(r["beats_midpoint_production"] for r in rows),
            "past_only": sum(r["beats_midpoint_past"] for r in rows),
            "loo": sum(r["beats_midpoint_loo"] for r in rows),
        },
        "rows": rows,
        "puzzle140": pred140,
        "notes": [
            "R2 = floor(cbrt(cbrt(k))).",
            "Midpoint baseline uses no solved keys: ninth root of (range_min+range_max)//2.",
            "fused_past_only refits global linreg on N>=67 with number < target; local+gaps already past-only.",
            "fused_loo excludes only the target (later keys allowed).",
            "scalar_mass is exact integer interval width / puzzle range width.",
        ],
    }
    out = ROOT / "output/heldout_r2_vs_midpoint.json"
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({
        "summary": result["summary"],
        "beats_midpoint_counts": result["beats_midpoint_counts"],
        "puzzle140": result["puzzle140"],
        "per_n": [
            {
                "n": r["n"],
                "r2_true": r["r2_true"],
                "mid_err": r["predictors"]["midpoint_ninth"]["rel_err"],
                "past_err": r["predictors"]["fused_past_only"]["rel_err"],
                "loo_err": r["predictors"]["fused_loo"]["rel_err"],
                "prod_err": r["predictors"]["fused_production"]["rel_err"],
                "mid_hit": r["predictors"]["midpoint_ninth"]["hit_2pct"],
                "past_hit": r["predictors"]["fused_past_only"]["hit_2pct"],
                "past_mass": r["predictors"]["fused_past_only"]["scalar_mass"],
                "mid_mass": r["predictors"]["midpoint_ninth"]["scalar_mass"],
                "beats_past": r["beats_midpoint_past"],
            }
            for r in rows
        ],
    }, indent=2))
    print(f"\nWrote {out}")


if __name__ == "__main__":
    main()
