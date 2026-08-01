#!/usr/bin/env python3
"""
Machine-check every theorem in ``papers/ctheory_arithmetic.tex``.

Writes ``papers/snapshots/ctheory_arithmetic.{json,md}``.  Exits non-zero if any
check fails, so it doubles as a regression guard on the paper's numbers.

    python3 scripts/verify_ctheory_theorems.py
    python3 scripts/verify_ctheory_theorems.py --no-write
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from kangaroo_solver.ctheory import decompose_full, reconstruct_full
from kangaroo_solver.ctheory_arithmetic import (
    anchor_break_point,
    anchor_formula,
    anchor_information_bits,
    anchor_miss_fraction,
    anchor_value_count,
    chi_square_p,
    coeff_upper_bound,
    cubic_digits,
    iroot,
    ks_uniform,
    required_prior_exponent,
    slot_budget,
    top_coeff_density,
    tower_anchor,
    tower_anchor_closed_form,
    tower_cost_exponent,
)
from kangaroo_solver.puzzle_db import load_puzzles

SEED = 20260730
ANCHOR_LEVELS = (3, 4, 5, 6, 7, 8)
BUDGET_TIERS = (67, 80, 100, 115, 130, 135, 140, 150, 160)
RADICES = (2, 3, 4, 5, 8, 16)
INFO_TIERS = (67, 100, 130, 135, 160)


def corpus() -> list[tuple[int, int]]:
    """(tier, key) for every solved puzzle with a published private key."""
    return [
        (p.number, int(p.private_key, 16))
        for p in load_puzzles()
        if p.private_key
    ]


def law_battery(keys: list[tuple[int, int]]) -> dict[str, int]:
    """The Tier I 'universal laws' as pass counts over a key set."""
    out = dict.fromkeys(
        ("total", "roundtrip", "c1_small", "c2_small", "d1_bound", "delta2_bound"), 0
    )
    for level in ANCHOR_LEVELS:
        out[f"s{level}_formula"] = 0
    for n, k in keys:
        d = decompose_full(k)
        out["total"] += 1
        out["roundtrip"] += reconstruct_full(d) == k
        out["c1_small"] += d.c1 in (0, 1, 2)
        out["c2_small"] += d.c2 in (0, 1, 2)
        out["d1_bound"] += d.d1 < d.r1 * d.r1
        out["delta2_bound"] += d.delta2 < d.r2 * d.r2
        for level in ANCHOR_LEVELS:
            out[f"s{level}_formula"] += (
                tower_anchor_closed_form(k, level) == anchor_formula(n, level)
            )
    return out


def check_digit_bounds(keys: list[tuple[int, int]]) -> dict:
    """Theorem 1: coefficients are bounded by arithmetic, not by key design."""
    table = [
        {
            "anchor": a,
            "max_coeff": coeff_upper_bound(a),
            "top_coeff_density": top_coeff_density(a),
        }
        for a in (1, 2, 3, 4, 5, 10, 100, 10**6, 2**44)
    ]
    rng = random.Random(SEED)
    violations = 0
    for _ in range(20_000):
        v = rng.getrandbits(rng.randint(1, 160)) + 1
        d = cubic_digits(v)
        if d.reconstruct() != v:
            violations += 1
        elif d.coeff > coeff_upper_bound(d.anchor) or d.rest >= d.anchor**2:
            violations += 1

    subsets = []
    for label, floor_n in (("all", 1), ("N>=20", 20), ("N>=67", 67)):
        sel = [(n, k) for n, k in keys if n >= floor_n]
        acc = {
            "subset": label,
            "keys": len(sel),
            "expected_top_c1": 0.0,
            "observed_top_c1": 0,
            "expected_top_c2": 0.0,
            "observed_top_c2": 0,
            "max_c1": 0,
            "max_c2": 0,
            "max_c1_anchor": 0,
            "max_c2_anchor": 0,
        }
        for _n, k in sel:
            d = decompose_full(k)
            acc["expected_top_c1"] += top_coeff_density(d.r1)
            acc["expected_top_c2"] += top_coeff_density(d.r2)
            acc["observed_top_c1"] += d.c1 >= coeff_upper_bound(d.r1)
            acc["observed_top_c2"] += d.c2 >= coeff_upper_bound(d.r2)
            if d.c1 > acc["max_c1"]:
                acc["max_c1"], acc["max_c1_anchor"] = d.c1, d.r1
            if d.c2 > acc["max_c2"]:
                acc["max_c2"], acc["max_c2_anchor"] = d.c2, d.r2
        subsets.append(acc)
    return {
        "bound_table": table,
        "random_trials": 20_000,
        "violations": violations,
        "subsets": subsets,
        "ok": violations == 0,
    }


def check_nested_radical() -> dict:
    """Theorem 2: iterated cube roots collapse to a single 3^level-th root."""
    rng = random.Random(SEED + 1)
    trials = mismatches = 0
    for _ in range(2_000):
        k = rng.getrandbits(rng.randint(1, 256)) + 1
        for level in range(1, 7):
            trials += 1
            if tower_anchor(k, level) != tower_anchor_closed_form(k, level):
                mismatches += 1
    return {"trials": trials, "mismatches": mismatches, "ok": mismatches == 0}


def check_anchor_exactness(keys: list[tuple[int, int]]) -> dict:
    """Theorem 3: the anchor formula fails iff a 3^level-th power sits below k."""
    per_level = []
    criterion_violations = 0
    for level in ANCHOR_LEVELS:
        observed = 0
        expected = 0.0
        tiers_exact = 0
        witnesses = []
        for n, k in keys:
            got = tower_anchor_closed_form(k, level)
            pred = anchor_formula(n, level)
            frac = anchor_miss_fraction(n, level)
            expected += frac
            tiers_exact += frac == 0.0
            miss = got != pred
            if miss != (k >= anchor_break_point(n, level)):
                criterion_violations += 1
            if miss:
                observed += 1
                witnesses.append({"n": n, "observed": got, "formula": pred})
        per_level.append(
            {
                "level": level,
                "divisor": 3**level,
                "observed_misses": observed,
                "expected_misses": expected,
                "tiers_exact_for_all_k": tiers_exact,
                "corpus": len(keys),
                "witnesses": witnesses,
            }
        )
    return {
        "per_level": per_level,
        "criterion_violations": criterion_violations,
        "n63_break_point": anchor_break_point(63, 3),
        "n63_miss_fraction": anchor_miss_fraction(63, 3),
        "ok": criterion_violations == 0,
    }


def check_anchor_information() -> dict:
    """Corollary: an anchor cannot carry more bits than its attainable range."""
    rows = []
    for n in INFO_TIERS:
        row = {"n": n}
        for level in (1, 2, 3, 4, 5):
            row[f"count_l{level}"] = anchor_value_count(n, level)
            row[f"bits_l{level}"] = anchor_information_bits(n, level)
        rows.append(row)
    return {"rows": rows, "ok": True}


def check_control(keys: list[tuple[int, int]], trials: int = 5) -> dict:
    """Control: uniform random keys satisfy the same laws at the same rates."""
    tiers = [n for n, _ in keys]
    rng = random.Random(SEED + 2)
    real = law_battery(keys)
    randoms = [
        law_battery([(n, rng.randrange(1 << (n - 1), 1 << n)) for n in tiers])
        for _ in range(trials)
    ]
    fields = [f for f in real if f != "total"]
    summary = []
    for f in fields:
        vals = [r[f] for r in randoms]
        summary.append(
            {
                "law": f,
                "real": real[f],
                "random_min": min(vals),
                "random_max": max(vals),
                "random_mean": sum(vals) / len(vals),
                "total": real["total"],
            }
        )
    separates = [s["law"] for s in summary if s["real"] > s["random_max"]]
    return {
        "trials": trials,
        "summary": summary,
        "laws_separating_real_from_random": separates,
        "ok": True,
    }


def check_digit_uniformity(keys: list[tuple[int, int]], floor_n: int = 20) -> dict:
    """Do the digits look designed?  KS against U[0,1) and chi-square on coefficients."""
    sel = [(n, k) for n, k in keys if n >= floor_n]
    fractions: dict[str, list[float]] = {"d1_over_r1sq": [], "delta2_over_r2sq": [], "delta3_over_s3sq": []}
    coeffs: dict[str, list[int]] = {"c1": [], "c2": []}
    for _n, k in sel:
        d = decompose_full(k)
        fractions["d1_over_r1sq"].append(d.d1 / (d.r1 * d.r1))
        fractions["delta2_over_r2sq"].append(d.delta2 / (d.r2 * d.r2))
        if d.s3 > 1:
            fractions["delta3_over_s3sq"].append(d.delta3 / (d.s3 * d.s3))
        coeffs["c1"].append(d.c1)
        coeffs["c2"].append(d.c2)

    ks_rows = []
    for name, sample in fractions.items():
        stat, p = ks_uniform(sample)
        ks_rows.append({"digit": name, "n": len(sample), "ks": stat, "p": p})

    chi_rows = []
    for name, obs in coeffs.items():
        counts = [sum(1 for c in obs if c == v) for v in (0, 1, 2)]
        counts.append(sum(1 for c in obs if c >= 3))
        total = len(obs)
        expected = [total / 3.0] * 3 + [0.0]
        # Fold the rare "coefficient is maximal" cell into the last uniform cell.
        expected[2] += expected[3]
        expected = expected[:3]
        observed = counts[:2] + [counts[2] + counts[3]]
        stat = sum((o - e) ** 2 / e for o, e in zip(observed, expected))
        chi_rows.append(
            {
                "coefficient": name,
                "observed": observed,
                "expected": expected,
                "chi2": stat,
                "dof": 2,
                "p": chi_square_p(stat, 2),
            }
        )
    significant = [r["digit"] for r in ks_rows if r["p"] < 0.01] + [
        r["coefficient"] for r in chi_rows if r["p"] < 0.01
    ]
    return {
        "floor_n": floor_n,
        "keys": len(sel),
        "ks": ks_rows,
        "chi_square": chi_rows,
        "significant_at_1pct": significant,
        "ok": True,
    }


def check_lattice_identity(tiers: tuple[int, ...] = (130, 135)) -> dict:
    """The 'feasible R2 lattice' is the plain integer range of the 9th root."""
    from kangaroo_solver.research import enumerate_feasible_r2_lattice

    rows = []
    for n in tiers:
        lattice = set(enumerate_feasible_r2_lattice(n))
        lo, hi = 1 << (n - 1), (1 << n) - 1
        plain = set(range(iroot(lo, 9), iroot(hi, 9) + 1))
        rows.append(
            {
                "n": n,
                "lattice_size": len(lattice),
                "anchor_range_size": len(plain),
                "identical": lattice == plain,
                "lo": min(plain),
                "hi": max(plain),
            }
        )
    return {"rows": rows, "ok": all(r["identical"] for r in rows)}


def check_slot_budget() -> dict:
    """Theorem 4: slot covering costs 2^(2M/3); parity needs M/6 bits of prior."""
    rows = [slot_budget(n).as_dict() for n in BUDGET_TIERS]
    bad = [
        r
        for r in rows
        if abs(r["required_prior_bits"] - r["interval_bits"] / 6) > 1.0
        or r["overhead_log2"] <= 0
    ]
    radix_rows = []
    for b in RADICES:
        sb = slot_budget(135, b)
        radix_rows.append(
            {
                "radix": b,
                "cost_exponent": tower_cost_exponent(b),
                "prior_exponent": required_prior_exponent(b),
                "n135_tower_ops_log2": sb.tower_ops_log2,
                "n135_required_prior_bits": sb.required_prior_bits,
            }
        )
    return {"tiers": rows, "radices": radix_rows, "ok": not bad, "outliers": bad}


def check_prior_ledger(n: int = 135, budgets: tuple[int, ...] = (1, 96, 1_195, 2_429, 7_287)) -> dict:
    """
    What a hunt asserts when it enumerates only ``B`` of the tier's slots.

    ``asserted_prior_bits`` is the information the slot choice claims to have
    about the anchor; ``speedup_log2`` is positive only when the claim is both
    correct and small enough to stay inside the kangaroo budget.
    """
    b = slot_budget(n)
    rows = []
    for count in budgets:
        run = math.log2(count)
        rows.append(
            {
                "slots_run": count,
                "asserted_prior_bits": b.slot_count_log2 - run,
                "cost_log2": run + b.cheapest_slot_ops_log2,
                "speedup_log2": b.plain_kangaroo_ops_log2 - run - b.cheapest_slot_ops_log2,
                "within_budget": run <= b.affordable_slots_log2,
            }
        )
    return {
        "n": n,
        "total_slots_log2": b.slot_count_log2,
        "affordable_slots_log2": b.affordable_slots_log2,
        "level2_anchor_bits": anchor_information_bits(n, 2),
        "rows": rows,
        "ok": True,
    }


def build_report() -> dict:
    keys = corpus()
    report = {
        "seed": SEED,
        "corpus_size": len(keys),
        "tiers": [n for n, _ in keys],
        "digit_bounds": check_digit_bounds(keys),
        "nested_radical": check_nested_radical(),
        "anchor_exactness": check_anchor_exactness(keys),
        "anchor_information": check_anchor_information(),
        "control": check_control(keys),
        "digit_uniformity": check_digit_uniformity(keys),
        "lattice_identity": check_lattice_identity(),
        "slot_budget": check_slot_budget(),
        "prior_ledger": check_prior_ledger(),
    }
    report["all_ok"] = all(
        v["ok"] for v in report.values() if isinstance(v, dict) and "ok" in v
    )
    return report


def render_markdown(r: dict) -> str:
    L: list[str] = []
    add = L.append
    add("# C-Theory arithmetic — machine-checked results")
    add("")
    add(
        f"Corpus: **{r['corpus_size']}** solved puzzle keys. "
        f"Seed `{r['seed']}`. Regenerate: `python3 scripts/verify_ctheory_theorems.py`."
    )
    add("")

    d = r["digit_bounds"]
    add("## Theorem 1 — coefficient bounds are arithmetic")
    add("")
    add("| anchor R | max possible C | P(C maximal) |")
    add("|---|---|---|")
    for row in d["bound_table"]:
        add(f"| {row['anchor']:,} | {row['max_coeff']} | {row['top_coeff_density']:.3e} |")
    add("")
    add(
        f"- {d['random_trials']:,} uniform random integers: **{d['violations']}** "
        "violations of `C <= 3 + 3//R` or `D < R^2`."
    )
    add("")
    add("| subset | keys | C1 maximal: exp / obs | C2 maximal: exp / obs | max C1 (at R1) | max C2 (at R2) |")
    add("|---|---|---|---|---|---|")
    for s in d["subsets"]:
        add(
            f"| {s['subset']} | {s['keys']} | "
            f"{s['expected_top_c1']:.2f} / {s['observed_top_c1']} | "
            f"{s['expected_top_c2']:.2f} / {s['observed_top_c2']} | "
            f"{s['max_c1']} (R1={s['max_c1_anchor']}) | "
            f"{s['max_c2']} (R2={s['max_c2_anchor']}) |"
        )
    add("")

    nr = r["nested_radical"]
    add("## Theorem 2 — nested radicals collapse")
    add("")
    add(
        f"`floor(floor(k**(1/3))**(1/3)...)` vs `floor(k**(1/3**level))`: "
        f"**{nr['mismatches']}** mismatches in {nr['trials']:,} trials."
    )
    add("")

    ae = r["anchor_exactness"]
    add("## Theorem 3 — when the anchor formula is exact")
    add("")
    add("| level | divisor 3^l | tiers exact for every k | observed misses | expected misses |")
    add("|---|---|---|---|---|")
    for row in ae["per_level"]:
        add(
            f"| {row['level']} | {row['divisor']:,} | "
            f"{row['tiers_exact_for_all_k']}/{row['corpus']} | "
            f"{row['observed_misses']} | {row['expected_misses']:.2f} |"
        )
    add("")
    add(
        f"- Exactness criterion `miss <=> k >= (A+1)**(3**l)` held on every key "
        f"({ae['criterion_violations']} violations)."
    )
    add(
        f"- The single S3 miss is at N=63: the formula breaks at "
        f"`5**27 = {ae['n63_break_point']:,}`, which covers the top "
        f"**{ae['n63_miss_fraction'] * 100:.1f}%** of that tier."
    )
    add("")

    ai = r["anchor_information"]
    add("## Corollary — anchor information content (bits)")
    add("")
    add("| N | L1 | L2 | L3 | L4 | L5 |")
    add("|---|---|---|---|---|---|")
    for row in ai["rows"]:
        cells = " | ".join(
            f"{row[f'bits_l{l}']:.2f} ({row[f'count_l{l}']:,})" for l in (1, 2, 3, 4, 5)
        )
        add(f"| {row['n']} | {cells} |")
    add("")

    li = r["lattice_identity"]
    add("## Corollary — the feasible R2 lattice is a plain integer range")
    add("")
    add("| N | lattice size | 9th-root range size | identical | range |")
    add("|---|---|---|---|---|")
    for row in li["rows"]:
        add(
            f"| {row['n']} | {row['lattice_size']:,} | {row['anchor_range_size']:,} | "
            f"{'yes' if row['identical'] else 'NO'} | [{row['lo']:,}, {row['hi']:,}] |"
        )
    add("")

    c = r["control"]
    add(f"## Control — {c['trials']} draws of uniform random keys in the same tiers")
    add("")
    add("| law | real | random min | random mean | random max | of |")
    add("|---|---|---|---|---|---|")
    for row in c["summary"]:
        add(
            f"| `{row['law']}` | {row['real']} | {row['random_min']} | "
            f"{row['random_mean']:.1f} | {row['random_max']} | {row['total']} |"
        )
    add("")
    sep = c["laws_separating_real_from_random"]
    add(
        "Laws where the real corpus beats every random draw: "
        + (", ".join(f"`{s}`" for s in sep) if sep else "**none**")
        + "."
    )
    add("")

    du = r["digit_uniformity"]
    add(f"## Do the digits look designed?  ({du['keys']} keys, N >= {du['floor_n']})")
    add("")
    add("| digit | samples | KS statistic | p vs U[0,1) |")
    add("|---|---|---|---|")
    for row in du["ks"]:
        add(f"| `{row['digit']}` | {row['n']} | {row['ks']:.4f} | {row['p']:.3f} |")
    add("")
    add("| coefficient | observed (0/1/2+) | expected | chi^2 (dof 2) | p |")
    add("|---|---|---|---|---|")
    for row in du["chi_square"]:
        obs = "/".join(str(v) for v in row["observed"])
        exp = "/".join(f"{v:.1f}" for v in row["expected"])
        add(f"| `{row['coefficient']}` | {obs} | {exp} | {row['chi2']:.3f} | {row['p']:.3f} |")
    add("")
    sig = du["significant_at_1pct"]
    add(
        "Statistics rejecting uniformity at the 1% level: "
        + (", ".join(f"`{s}`" for s in sig) if sig else "**none**")
        + "."
    )
    add("")

    sb = r["slot_budget"]
    add("## Theorem 4 — slot budget")
    add("")
    add(
        "| N | anchors x coeffs | widest slot | tower cost (>=) | plain kangaroo | "
        "overhead | affordable slots | prior needed |"
    )
    add("|---|---|---|---|---|---|---|---|")
    for row in sb["tiers"]:
        add(
            f"| {row['n']} | 2^{row['slot_count_log2']:.2f} | "
            f"2^{row['max_slot_width_log2']:.2f} | 2^{row['tower_ops_log2']:.2f} | "
            f"2^{row['plain_kangaroo_ops_log2']:.2f} | "
            f"2^{row['overhead_log2']:.2f} | 2^{row['affordable_slots_log2']:.2f} | "
            f"{row['required_prior_bits']:.2f} bits |"
        )
    add("")
    add("### Radix generalisation (evaluated at N=135)")
    add("")
    add("| radix b | cost exponent (b+1)/2b | prior exponent 1/2b | tower ops | prior needed |")
    add("|---|---|---|---|---|")
    for row in sb["radices"]:
        add(
            f"| {row['radix']} | {row['cost_exponent']:.4f} | {row['prior_exponent']:.4f} | "
            f"2^{row['n135_tower_ops_log2']:.2f} | "
            f"{row['n135_required_prior_bits']:.1f} bits |"
        )
    add("")
    pl = r["prior_ledger"]
    add(f"## Prior ledger at N={pl['n']}")
    add("")
    add(
        f"Total slots 2^{pl['total_slots_log2']:.2f}; affordable within the plain "
        f"kangaroo budget 2^{pl['affordable_slots_log2']:.2f}; the level-2 anchor R2 "
        f"can supply at most {pl['level2_anchor_bits']:.2f} bits."
    )
    add("")
    add("| slots enumerated | prior asserted | total cost | speedup vs plain kangaroo | within budget |")
    add("|---|---|---|---|---|")
    for row in pl["rows"]:
        add(
            f"| {row['slots_run']:,} | {row['asserted_prior_bits']:.2f} bits | "
            f"2^{row['cost_log2']:.2f} | 2^{row['speedup_log2']:.2f} | "
            f"{'yes' if row['within_budget'] else 'no'} |"
        )
    add("")

    add(f"**All checks passed: {r['all_ok']}**")
    add("")
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--no-write", action="store_true", help="print only")
    args = ap.parse_args()

    report = build_report()
    md = render_markdown(report)
    print(md)

    if not args.no_write:
        out = _ROOT / "papers" / "snapshots"
        out.mkdir(parents=True, exist_ok=True)
        (out / "ctheory_arithmetic.json").write_text(json.dumps(report, indent=2))
        (out / "ctheory_arithmetic.md").write_text(md)
        print(f"wrote {out / 'ctheory_arithmetic.md'}", file=sys.stderr)

    return 0 if report["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
