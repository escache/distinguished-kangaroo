#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════
# --- agentflow:file-semantics ---
# SPEC-ID:     RESEARCH/ANALYSIS/ANALYZE_DEEPER_DECOMPOSITION_LIMITS
# SYSTEM:      RESEARCH — registry subsystem ANALYSIS
# OUTCOME:     REJECTED
# TIER:        —
# SUMMARY:     Related pytest module failed or missing.
# EVIDENCE:
#   - [FAIL] pytest: no related test module found
#   - [PASS] probe: --help exit 0
# UPDATED:     2026-08-02T12:30:51Z by agentflow.characterize
# --- end:file-semantics ---
# ═══════════════════════════════════════════════════════════════
"""
Can decomposing R1 / R2 / Δ / D1 *further* narrow the search? — definitive test.

You can recurse the cube decomposition on any remainder forever
(rem = R0³ + C0·R0² + ε, then decompose R0 and ε, ...). This script asks the
only question that matters: does going deeper ever *reduce the work*?

Three measurements on the solved keys (plus a random-integer control):

1. Entropy conservation — the product of a component's sub-ranges reconstructs
   its original range (decomposition never shrinks the space; the per-level ×3
   from C0 slightly *grows* it).
2. Full-tree entropy — summed bits of all free coordinates ≈ key entropy (N-1).
3. Sub-digit uniformity — deep C0 digits look non-uniform, but a random-integer
   control shows the identical skew, proving it is a property of the *map*, not
   the keys (so it carries no information about which key you have).

  python3 analyze_deeper_decomposition_limits.py
"""

from __future__ import annotations

import argparse
import json
import math
import random
from collections import Counter
from pathlib import Path

from kangaroo_solver.ctheory import (
    decompose_full,
    decompose_remainder,
    reconstruct_remainder,
)
from kangaroo_solver.puzzle_db import load_puzzles

K135 = 0x6D9392A16883F90903D5F78DA57AF07EB2


def key_of(p) -> int | None:
    if p.number == 135:
        return K135
    return int(p.private_key, 16) if p.private_key else None


def free_coords(rem: int, depth: int = 0, maxdepth: int = 12) -> list[tuple[str, int, int]]:
    """Recursively split `rem` into (label, value, range_size) free digits."""
    if rem <= 3 or depth >= maxdepth:
        return [("leaf", rem, max(1, rem + 1))]
    r0, c0, eps = decompose_remainder(rem)
    assert reconstruct_remainder(r0, c0, eps) == rem
    out: list[tuple[str, int, int]] = [(f"C0@{depth}", c0, 3)]
    out += free_coords(r0, depth + 1, maxdepth)
    out += free_coords(eps, depth + 1, maxdepth)
    return out


def entropy_conservation_examples() -> list[dict]:
    d = decompose_full(K135)
    rows = []
    for name, val, full_range in (("D1", d.d1, d.r1 * d.r1), ("Δ2", d.delta2, d.r2 * d.r2)):
        r0, _c0, _eps = decompose_remainder(val)
        r0_range = r0 + 1
        eps_range = max(1, r0 * r0)
        product = 3 * r0_range * eps_range
        rows.append({
            "component": name,
            "orig_range_bits": round(math.log2(full_range), 1),
            "c0_choices": 3,
            "r0_range_bits": round(math.log2(r0_range), 1),
            "eps_range_bits": round(math.log2(eps_range), 1),
            "product_bits": round(math.log2(product), 1),
        })
    return rows


def full_tree_entropy() -> list[dict]:
    rows = []
    for p in sorted(load_puzzles(), key=lambda x: x.number):
        if p.number < 100:
            continue
        k = key_of(p)
        if k is None:
            continue
        coords = free_coords(k)
        total = sum(math.log2(rng) for _, _, rng in coords)
        key_bits = math.log2(p.range_max - p.range_min + 1)
        rows.append({
            "n": p.number,
            "key_bits": round(key_bits, 1),
            "sum_free_coord_bits": round(total, 1),
            "n_coords": len(coords),
        })
    return rows


def _chisq3(counter: Counter) -> tuple[float, int]:
    vals = [counter.get(i, 0) for i in range(3)]
    n = sum(vals)
    if n < 30:
        return float("nan"), n
    exp = n / 3
    return sum((v - exp) ** 2 / exp for v in vals), n


def _collect_c0(values, maxdepth: int = 6) -> dict[int, Counter]:
    counters: dict[int, Counter] = {}

    def rec(rem: int, depth: int = 0) -> None:
        if rem <= 3 or depth >= maxdepth:
            return
        r0, c0, eps = decompose_remainder(rem)
        counters.setdefault(depth, Counter())[c0] += 1
        rec(r0, depth + 1)
        rec(eps, depth + 1)

    for v in values:
        rec(v)
    return counters


def subdigit_key_vs_random(seed: int = 42) -> dict:
    # Keys: decompose D1, Δ2, δ3, δ4 of every solved key
    key_vals: list[int] = []
    for p in load_puzzles():
        k = key_of(p)
        if k is None:
            continue
        d = decompose_full(k)
        key_vals += [d.d1, d.delta2, d.delta3, d.delta4]
    key_c0 = _collect_c0(key_vals)

    # Control: random integers of comparable magnitude
    rng = random.Random(seed)
    rand_vals = [rng.getrandbits(rng.randint(30, 90)) for _ in range(5000)]
    rand_c0 = _collect_c0(rand_vals)

    def summarize(counters):
        out = []
        for depth in sorted(counters):
            c = counters[depth]
            x2, n = _chisq3(c)
            if n < 30:
                continue
            out.append({
                "depth": depth,
                "counts": [c.get(0, 0), c.get(1, 0), c.get(2, 0)],
                "n": n,
                "chisq": round(x2, 1),
                "c0_zero_pct": round(100 * c.get(0, 0) / n, 0),
                "uniform": x2 < 5.99,
            })
        return out

    return {"keys": summarize(key_c0), "random_control": summarize(rand_c0)}


def render_md(examples, tree, subdigit) -> str:
    lines = [
        "# Can decomposing R1 / R2 / Δ / D1 further narrow the search?",
        "",
        "**Answer: no.** You can recurse the cube decomposition on any remainder "
        "forever, but each split conserves entropy and the biases that appear are "
        "properties of the decomposition *map*, not of the keys.",
        "",
        "## 1. Entropy conservation — splitting a component does not shrink it",
        "",
        "`rem = R0³ + C0·R0² + ε`. To search a component blind you must search **all** "
        "its sub-parts, whose ranges multiply back to the original (the per-level ×3 from "
        "C0 makes it slightly *worse*).",
        "",
        "| Component | orig range | → C0 | × R0 range | × ε range | = product |",
        "|-----------|-----------:|-----:|-----------:|----------:|----------:|",
    ]
    for r in examples:
        lines.append(
            f"| {r['component']} | 2^{r['orig_range_bits']} | ×3 | "
            f"2^{r['r0_range_bits']} | 2^{r['eps_range_bits']} | "
            f"**2^{r['product_bits']}** |"
        )

    lines += [
        "",
        "## 2. Full recursive tree — total free-coordinate entropy ≈ key entropy",
        "",
        "Decompose the whole key into every free digit at every depth and sum their "
        "range-bits. It equals the key's own bit length (the small excess is the ×3 "
        "overhead per C0 digit). **Nothing is removed — only reshuffled.**",
        "",
        "| N | key bits | Σ free-coord bits | # coords |",
        "|---|---------:|------------------:|---------:|",
    ]
    for r in tree:
        lines.append(
            f"| {r['n']} | {r['key_bits']} | {r['sum_free_coord_bits']} | {r['n_coords']} |"
        )

    lines += [
        "",
        "## 3. The deep-digit 'bias' is a map artifact, not key structure",
        "",
        "Deep `C0` sub-digits skew toward 0 on the solved keys — which looks like "
        "exploitable structure. But **plain random integers show the identical skew**, "
        "so the bias is a fixed feature of the cube-decomposition function and carries "
        "**zero information** about which key you have.",
        "",
        "| Depth | keys counts{0,1,2} | keys χ² | random counts{0,1,2} | random χ² |",
        "|-------|--------------------|--------:|----------------------|----------:|",
    ]
    rand_by_depth = {r["depth"]: r for r in subdigit["random_control"]}
    for kr in subdigit["keys"]:
        rr = rand_by_depth.get(kr["depth"], {})
        rc = rr.get("counts", ["—", "—", "—"])
        rx = rr.get("chisq", "—")
        lines.append(
            f"| {kr['depth']} | {{{kr['counts'][0]},{kr['counts'][1]},{kr['counts'][2]}}} | "
            f"{kr['chisq']} | {{{rc[0]},{rc[1]},{rc[2]}}} | {rx} |"
        )

    lines += [
        "",
        "Both columns skew the same way. A bias identical across *all* integers cannot "
        "distinguish the target key from any other candidate, so it cannot narrow a search.",
        "",
        "## Verdict",
        "",
        "Deeper decomposition of R1, R2, Δ2, D1, or any sub-remainder is always possible "
        "and always a **bijection that conserves entropy**. It reorganizes the same "
        "`N−1` bits into more, smaller coordinates; it never reduces the product of their "
        "ranges. The only 'patterns' that emerge are deterministic properties of the "
        "decomposition map (leading-digit skew), which are the same for every integer and "
        "therefore useless for prediction. There is no depth at which random data becomes "
        "predictable.",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-o", type=Path, default=Path("output/deeper_decomposition_limits.md"))
    ap.add_argument("--json", type=Path, default=Path("output/deeper_decomposition_limits.json"))
    args = ap.parse_args()

    examples = entropy_conservation_examples()
    tree = full_tree_entropy()
    subdigit = subdigit_key_vs_random()

    report = render_md(examples, tree, subdigit)
    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(report)
    args.json.write_text(json.dumps(
        {"entropy_conservation": examples, "full_tree": tree, "subdigit": subdigit},
        indent=2,
    ))

    print(report)
    print(f"Wrote {args.o} and {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
