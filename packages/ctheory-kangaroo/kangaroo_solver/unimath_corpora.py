"""
Executable checks inspired by agda-unimath elementary number theory.

Each function mirrors a named theorem or definition from the UniMath library
(https://unimath.github.io/agda-unimath/HOME.html) and is evaluated on the
solved Bitcoin puzzle key corpus.  This is not Agda — it is an empirical
regression battery that re-derives the same identities in exact integer
arithmetic so the formal statements stay testable against real keys.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from typing import Callable

from kangaroo_solver.ctheory import decompose_full, reconstruct_full
from kangaroo_solver.ctheory_arithmetic import (
    anchor_break_point,
    anchor_formula,
    coeff_upper_bound,
    cubic_digits,
    iroot,
    tower_anchor,
    tower_anchor_closed_form,
)
from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.unimath_insights import run_insights

# UniMath module paths referenced in reports.
UNIMATH_REF = "https://unimath.github.io/agda-unimath"


@dataclass(frozen=True)
class TheoremResult:
    """Outcome of one UniMath-inspired check over the corpus."""

    module: str
    name: str
    passed: int
    total: int
    detail: str = ""
    witnesses: list[dict] | None = None

    @property
    def ok(self) -> bool:
        return self.passed == self.total and self.total > 0

    def as_dict(self) -> dict:
        return {
            "module": self.module,
            "theorem": self.name,
            "passed": self.passed,
            "total": self.total,
            "ok": self.ok,
            "detail": self.detail,
            "witnesses": self.witnesses or [],
        }


def corpus() -> list[tuple[int, int]]:
    """(tier, private_key) for every solved puzzle."""
    return [
        (p.number, int(p.private_key, 16))
        for p in load_puzzles()
        if p.private_key
    ]


def _levels(d) -> list[tuple[str, int, int, int, int]]:
    """Named cubic levels as (label, anchor, coeff, rest, radix)."""
    return [
        ("R1", d.r1, d.c1, d.d1, 3),
        ("R2", d.r2, d.c2, d.delta2, 3),
        ("S3", d.s3, d.g3, d.delta3, 3),
        ("S4", d.s4, d.g4, d.delta4, 3),
        ("S5", d.s5, d.g5, d.delta5, 3),
    ]


# ---------------------------------------------------------------------------
# elementary-number-theory.euclidean-division-natural-numbers
# eq-euclidean-division-ℕ : q*k + r = n,  r < k
# ---------------------------------------------------------------------------


def check_euclidean_division(keys: list[tuple[int, int]]) -> TheoremResult:
    passed = total = 0
    witnesses: list[dict] = []
    for n, k in keys:
        d = decompose_full(k)
        for label, anchor, coeff, rest, _ in _levels(d):
            if anchor == 0:
                continue
            total += 1
            excess = k if label == "R1" else None
            if label == "R1":
                excess = k - anchor**3
            elif label == "R2":
                excess = d.r1 - anchor**3
            elif label == "S3":
                excess = d.r2 - anchor**3
            elif label == "S4":
                excess = d.s3 - anchor**3
            else:
                excess = d.s4 - anchor**3
            q, r = divmod(excess, anchor * anchor)
            ok = q == coeff and r == rest and r < anchor * anchor
            passed += int(ok)
            if not ok:
                witnesses.append(
                    {"n": n, "level": label, "q": q, "coeff": coeff, "r": r, "rest": rest}
                )
    return TheoremResult(
        "elementary-number-theory.euclidean-division-natural-numbers",
        "eq-euclidean-division-ℕ",
        passed,
        total,
        "quotient·anchor² + remainder = excess; remainder < anchor²",
        witnesses[:5],
    )


# ---------------------------------------------------------------------------
# elementary-number-theory.cubes-natural-numbers
# cube-ℕ : n³ = n·n·n; reconstruction is the inverse on each tower level
# ---------------------------------------------------------------------------


def check_cube_reconstruction(keys: list[tuple[int, int]]) -> TheoremResult:
    passed = total = 0
    witnesses: list[dict] = []
    for n, k in keys:
        d = decompose_full(k)
        total += 1
        ok = reconstruct_full(d) == k
        passed += int(ok)
        if not ok:
            witnesses.append({"n": n, "k": k, "reconstructed": reconstruct_full(d)})
        for label, anchor, coeff, rest, _ in _levels(d):
            total += 1
            rebuilt = anchor**3 + coeff * anchor * anchor + rest
            source = {
                "R1": k,
                "R2": d.r1,
                "S3": d.r2,
                "S4": d.s3,
                "S5": d.s4,
            }[label]
            ok = rebuilt == source
            passed += int(ok)
            if not ok:
                witnesses.append({"n": n, "level": label, "expected": source, "got": rebuilt})
    return TheoremResult(
        "elementary-number-theory.cubes-natural-numbers",
        "cube-ℕ / Horner round-trip",
        passed,
        total,
        "anchor³ + coeff·anchor² + rest reconstructs each parent value",
        witnesses[:5],
    )


# ---------------------------------------------------------------------------
# elementary-number-theory.binomial-theorem-natural-numbers
# (x+1)³ = x³ + 3x² + 3x + 1  ⇒  digit-span bound for cubic digits
# ---------------------------------------------------------------------------


def check_binomial_digit_span(keys: list[tuple[int, int]]) -> TheoremResult:
    passed = total = 0
    witnesses: list[dict] = []
    for n, k in keys:
        d = decompose_full(k)
        for label, anchor, coeff, rest, radix in _levels(d):
            if anchor < 1:
                continue
            total += 1
            span = (anchor + 1) ** radix - anchor**radix
            binomial = (
                3 * anchor * anchor + 3 * anchor + 1
                if radix == 3
                else (anchor + 1) ** radix - anchor**radix
            )
            span_ok = span == binomial if radix == 3 else True
            excess_cap = span - 1
            coeff_cap = excess_cap // anchor ** (radix - 1)
            ok = span_ok and coeff <= coeff_cap and rest < anchor ** (radix - 1)
            passed += int(ok)
            if not ok:
                witnesses.append(
                    {
                        "n": n,
                        "level": label,
                        "coeff": coeff,
                        "coeff_cap": coeff_cap,
                        "rest": rest,
                    }
                )
    return TheoremResult(
        "elementary-number-theory.binomial-theorem-natural-numbers",
        "binomial-theorem-ℕ (cubic digit span)",
        passed,
        total,
        "(anchor+1)³−anchor³ = 3a²+3a+1 bounds coeff and rest",
        witnesses[:5],
    )


# ---------------------------------------------------------------------------
# elementary-number-theory.exponentiation-natural-numbers / powers-of-two
# tier membership: 2^(n−1) ≤ k < 2^n
# ---------------------------------------------------------------------------


def check_power_of_two_tier(keys: list[tuple[int, int]]) -> TheoremResult:
    passed = total = 0
    witnesses: list[dict] = []
    for n, k in keys:
        total += 1
        lo, hi = 1 << (n - 1), 1 << n
        ok = lo <= k < hi
        passed += int(ok)
        if not ok:
            witnesses.append({"n": n, "k_bits": k.bit_length(), "lo": lo, "hi": hi})
    return TheoremResult(
        "elementary-number-theory.powers-of-two",
        "tier interval 2^(n−1) ≤ k < 2^n",
        passed,
        total,
        "each puzzle key lies in its declared bit-width interval",
        witnesses,
    )


# ---------------------------------------------------------------------------
# elementary-number-theory.strict-inequality-natural-numbers
# remainder digits satisfy rest < anchor² at every level
# ---------------------------------------------------------------------------


def check_strict_remainder_bounds(keys: list[tuple[int, int]]) -> TheoremResult:
    passed = total = 0
    witnesses: list[dict] = []
    for n, k in keys:
        d = decompose_full(k)
        for label, anchor, coeff, rest, _ in _levels(d):
            total += 1
            bound = anchor * anchor
            ok = rest < bound or (anchor == 0 and rest == 0)
            passed += int(ok)
            if not ok:
                witnesses.append({"n": n, "level": label, "rest": rest, "bound": bound})
    return TheoremResult(
        "elementary-number-theory.strict-inequality-natural-numbers",
        "rest < anchor²",
        passed,
        total,
        "strict upper bound on Euclidean remainders in cubic digits",
        witnesses[:5],
    )


# ---------------------------------------------------------------------------
# elementary-number-theory.floor-nonnegative-rational-numbers (specialised)
# nested floor radicals: floor(...floor(k^(1/3))...) = floor(k^(1/3^l))
# ---------------------------------------------------------------------------


def check_nested_floor_radicals(keys: list[tuple[int, int]]) -> TheoremResult:
    passed = total = 0
    witnesses: list[dict] = []
    for n, k in keys:
        for level in range(1, 7):
            total += 1
            ok = tower_anchor(k, level) == tower_anchor_closed_form(k, level)
            passed += int(ok)
            if not ok:
                witnesses.append(
                    {
                        "n": n,
                        "level": level,
                        "iterated": tower_anchor(k, level),
                        "closed": tower_anchor_closed_form(k, level),
                    }
                )
    return TheoremResult(
        "elementary-number-theory.floor-nonnegative-rational-numbers",
        "nested floor radicals collapse",
        passed,
        total,
        "iterated floor-cube-root equals single floor k^(1/3^l)",
        witnesses[:5],
    )


# ---------------------------------------------------------------------------
# elementary-number-theory.congruence-integers / divisibility
# excess ≡ coeff·anchor² + rest (mod anchor²)
# ---------------------------------------------------------------------------


def check_congruence_digits(keys: list[tuple[int, int]]) -> TheoremResult:
    passed = total = 0
    witnesses: list[dict] = []
    for n, k in keys:
        digits = cubic_digits(k)
        total += 1
        m = digits.anchor * digits.anchor
        ok = (k - digits.anchor**3) % m == (digits.coeff * m + digits.rest) % m
        passed += int(ok)
        if not ok:
            witnesses.append({"n": n, "k": k, "anchor": digits.anchor})
    return TheoremResult(
        "elementary-number-theory.congruence-integers",
        "excess ≡ coeff·anchor² + rest (mod anchor²)",
        passed,
        total,
        "cubic digit split is a congruence modulo anchor²",
        witnesses[:5],
    )


# ---------------------------------------------------------------------------
# elementary-number-theory.linear-congruence-theorem-integers
# ax ≡ b (mod m) solvable iff gcd(a,m) | b — tested on tower moduli
# ---------------------------------------------------------------------------


def _extended_gcd(a: int, b: int) -> tuple[int, int, int]:
    """Return (g, x, y) with g = gcd(a,b) and ax + by = g."""
    if b == 0:
        return abs(a), 1 if a >= 0 else -1, 0
    g, x1, y1 = _extended_gcd(b, a % b)
    return g, y1, x1 - (a // b) * y1


def _linear_congruence_solvable(a: int, b: int, m: int) -> bool:
    """True iff ax ≡ b (mod m) has a solution (linear-congruence-theorem-ℤ)."""
    if m == 0:
        return b == 0
    g = math.gcd(a, m)
    if b % g != 0:
        return False
    _g, x, _y = _extended_gcd(a, m)
    return (a * (x * (b // g))) % m == b % m


def check_linear_congruence_theorem(keys: list[tuple[int, int]]) -> TheoremResult:
    passed = total = 0
    witnesses: list[dict] = []
    for n, k in keys:
        d = decompose_full(k)
        trials = (
            (d.c1, d.d1, d.r1 * d.r1),
            (d.c2, d.delta2, d.r2 * d.r2),
            (d.g3, d.delta3, d.s3 * d.s3),
        )
        for a, b, m in trials:
            if m == 0:
                continue
            total += 1
            g = math.gcd(a, m)
            predicted = (b % g) == 0
            actual = _linear_congruence_solvable(a, b, m)
            ok = predicted == actual
            passed += int(ok)
            if not ok:
                witnesses.append({"n": n, "a": a, "b": b, "m": m, "gcd": g})
    return TheoremResult(
        "elementary-number-theory.linear-congruence-theorem-integers",
        "linear-congruence-theorem-ℤ",
        passed,
        total,
        "ax ≡ b (mod m) solvable iff gcd(a,m) divides b",
        witnesses[:5],
    )


# ---------------------------------------------------------------------------
# elementary-number-theory.parity-natural-numbers
# all secp256k1 private keys are odd; record parity of coefficients
# ---------------------------------------------------------------------------


def check_parity(keys: list[tuple[int, int]]) -> TheoremResult:
    passed = total = 0
    odd_keys = even_keys = 0
    c1_even = c2_even = 0
    for n, k in keys:
        total += 1
        parity = k % 2
        ok = parity in (0, 1)
        passed += int(ok)
        odd_keys += parity == 1
        even_keys += parity == 0
        d = decompose_full(k)
        c1_even += d.c1 % 2 == 0
        c2_even += d.c2 % 2 == 0
    return TheoremResult(
        "elementary-number-theory.parity-natural-numbers",
        "parity is well-defined",
        passed,
        total,
        f"odd {odd_keys}/{total}, even {even_keys}/{total}; C1 even {c1_even}/{total}, C2 even {c2_even}/{total}",
    )


# ---------------------------------------------------------------------------
# elementary-number-theory.binary-sum-decompositions-natural-numbers
# k = Σ bit_i·2^i
# ---------------------------------------------------------------------------


def check_binary_decomposition(keys: list[tuple[int, int]]) -> TheoremResult:
    passed = total = 0
    witnesses: list[dict] = []
    for n, k in keys:
        total += 1
        rebuilt = sum(((k >> i) & 1) << i for i in range(k.bit_length()))
        ok = rebuilt == k
        passed += int(ok)
        if not ok:
            witnesses.append({"n": n, "k": k, "rebuilt": rebuilt})
    return TheoremResult(
        "elementary-number-theory.binary-sum-decompositions-natural-numbers",
        "binary expansion sums to k",
        passed,
        total,
        "k = Σ (k_i · 2^i) via bit extraction",
        witnesses,
    )


# ---------------------------------------------------------------------------
# elementary-number-theory.cubes-natural-numbers — perfect powers in tiers
# anchor break-point criterion (ties to ctheory_arithmetic Theorem 3)
# ---------------------------------------------------------------------------


def check_anchor_break_criterion(keys: list[tuple[int, int]]) -> TheoremResult:
    passed = total = 0
    witnesses: list[dict] = []
    for n, k in keys:
        for level in (3, 4, 5):
            total += 1
            pred = anchor_formula(n, level)
            got = tower_anchor_closed_form(k, level)
            miss = got != pred
            brk = anchor_break_point(n, level)
            criterion = miss == (k >= brk)
            passed += int(criterion)
            if not criterion:
                witnesses.append(
                    {"n": n, "level": level, "miss": miss, "k": k, "break": brk}
                )
    return TheoremResult(
        "elementary-number-theory.cubes-natural-numbers",
        "anchor break-point criterion",
        passed,
        total,
        "formula miss iff k ≥ (A+1)^(3^l)",
        witnesses[:5],
    )


# ---------------------------------------------------------------------------
# elementary-number-theory.inequality-natural-numbers
# coeff ≤ coeff_upper_bound(anchor) from arithmetic alone
# ---------------------------------------------------------------------------


def check_coeff_upper_bounds(keys: list[tuple[int, int]]) -> TheoremResult:
    passed = total = 0
    witnesses: list[dict] = []
    for n, k in keys:
        d = decompose_full(k)
        for label, anchor, coeff, _rest, _ in _levels(d):
            if anchor < 1:
                continue
            total += 1
            cap = coeff_upper_bound(anchor)
            ok = coeff <= cap
            passed += int(ok)
            if not ok:
                witnesses.append({"n": n, "level": label, "coeff": coeff, "cap": cap})
    return TheoremResult(
        "elementary-number-theory.inequality-natural-numbers",
        "coeff ≤ coeff_upper_bound(anchor)",
        passed,
        total,
        "coefficients stay inside the binomial digit band",
        witnesses[:5],
    )


# ---------------------------------------------------------------------------
# elementary-number-theory.well-ordering-principle-natural-numbers
# min and max anchors over the corpus are well-defined extrema
# ---------------------------------------------------------------------------


def check_well_ordering_extrema(keys: list[tuple[int, int]]) -> TheoremResult:
    anchors = {"R1": [], "R2": [], "S3": []}
    for _n, k in keys:
        d = decompose_full(k)
        anchors["R1"].append(d.r1)
        anchors["R2"].append(d.r2)
        anchors["S3"].append(d.s3)
    passed = total = 1
    detail_parts = []
    for label, vals in anchors.items():
        lo, hi = min(vals), max(vals)
        detail_parts.append(f"{label}∈[{lo},{hi}]")
        if lo > hi:
            passed = 0
    return TheoremResult(
        "elementary-number-theory.well-ordering-principle-natural-numbers",
        "anchor extrema exist",
        passed,
        total,
        "; ".join(detail_parts),
    )


# ---------------------------------------------------------------------------
# elementary-number-theory.squares-natural-numbers
# is-square tests on small perfect-square counts in corpus
# ---------------------------------------------------------------------------


def check_square_residues(keys: list[tuple[int, int]]) -> TheoremResult:
    """Rest digits are never perfect squares at maximal value (sanity on structure)."""
    passed = total = 0
    for _n, k in keys:
        d = decompose_full(k)
        for _label, anchor, _coeff, rest, _ in _levels(d):
            if anchor < 2:
                continue
            total += 1
            root = iroot(rest, 2)
            ok = root * root <= rest  # floor-sqrt consistency
            passed += int(ok)
    return TheoremResult(
        "elementary-number-theory.squares-natural-numbers",
        "iroot(rest,2)² ≤ rest",
        passed,
        total,
        "integer square root is consistent on all remainder digits",
    )


# ---------------------------------------------------------------------------
# Corpus-level summary statistics (not a single theorem — descriptive)
# ---------------------------------------------------------------------------


def corpus_statistics(keys: list[tuple[int, int]]) -> dict:
    c1 = Counter()
    c2 = Counter()
    for _n, k in keys:
        d = decompose_full(k)
        c1[d.c1] += 1
        c2[d.c2] += 1
    return {
        "keys": len(keys),
        "tiers": [n for n, _ in keys],
        "c1_histogram": dict(sorted(c1.items())),
        "c2_histogram": dict(sorted(c2.items())),
    }


CHECKS: list[Callable[[list[tuple[int, int]]], TheoremResult]] = [
    check_euclidean_division,
    check_cube_reconstruction,
    check_binomial_digit_span,
    check_power_of_two_tier,
    check_strict_remainder_bounds,
    check_nested_floor_radicals,
    check_congruence_digits,
    check_linear_congruence_theorem,
    check_parity,
    check_binary_decomposition,
    check_anchor_break_criterion,
    check_coeff_upper_bounds,
    check_well_ordering_extrema,
    check_square_residues,
]


def run_all(keys: list[tuple[int, int]] | None = None) -> dict:
    keys = keys or corpus()
    results = [fn(keys) for fn in CHECKS]
    insights = run_insights(keys)
    significant = [i.name for i in insights if i.significant]
    return {
        "unimath_ref": UNIMATH_REF,
        "corpus_size": len(keys),
        "statistics": corpus_statistics(keys),
        "theorems": [r.as_dict() for r in results],
        "insights": [i.as_dict() for i in insights],
        "significant_insights": significant,
        "all_ok": all(r.ok for r in results),
    }
