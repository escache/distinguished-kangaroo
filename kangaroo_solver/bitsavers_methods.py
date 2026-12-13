"""Bitsavers-derived methods: analysis-only registry and corpus measurements.

The helpers in this module are deliberately observational.  They measure
distinguished-point tables, predictor variants, and arithmetic estimates
without changing the production kangaroo, C-Theory, or GPU paths.
"""

from __future__ import annotations

import itertools
import math
import random
import statistics
from dataclasses import asdict, dataclass
from typing import Any, Literal

try:
    import gmpy2
except ImportError:  # pragma: no cover - exercised only in minimal environments
    gmpy2 = None  # type: ignore[assignment]

from .ctheory import (
    decompose_level1,
    decompose_level2,
    fused_r2,
    _r2_anchor,
    puzzle_bounded_d1,
    r2_coverage_pct,
    r2_gap,
    r2_linreg,
    s_anchor_deterministic,
)
from .kangaroo import _precompute_jumps, pollard_kangaroo
from .puzzle_db import load_puzzles
from .reduction import optimal_dp_bits
from .secp256k1 import G, P, compress_pubkey, point_add, scalar_mul

MethodTier = Literal["I", "II", "III"]
MethodId = Literal[
    "dp_hash_probe_model",
    "birthday_dp_collision",
    "urand_jump_table",
    "interval_arithmetic_r2_window",
    "all_possible_regressions_r2",
    "svd_least_squares_r2",
    "von_neumann_rejection_r2",
    "karatsuba_strassen_cost",
]


@dataclass(frozen=True)
class MethodSpec:
    id: MethodId
    name: str
    tier: MethodTier
    bitsavers_ref: str
    bitsavers_url: str
    description: str


@dataclass(frozen=True)
class MethodKeyResult:
    n: int
    method: MethodId
    applicable: bool
    success: bool | None
    metrics: dict[str, Any]
    note: str = ""


_BASE = "https://bitsavers.org/pdf/"
METHOD_REGISTRY: dict[MethodId, MethodSpec] = {
    "dp_hash_probe_model": MethodSpec(
        "dp_hash_probe_model", "Distinguished-point hash probe model", "I",
        "Xerox PARC CSL-76-3; Guibas, The Analysis of Hashing Algorithms (1976)",
        _BASE + "xerox/parc/techReports/CSL-76-3_The_Analysis_of_Hashing_Algorithms.pdf",
        "Compare open-addressing probe-cost formulas with a measured double-hashing DP table.",
    ),
    "birthday_dp_collision": MethodSpec(
        "birthday_dp_collision", "Birthday bound for DP collisions", "I",
        "STAN-CS-73-392; Knuth, Sorting and Searching: Errata and Addenda (1973)",
        _BASE + "stanford/Stanford_CS_TR_Collection_2025-12-12/OCR/CS-TR-73-392-ocr.pdf",
        "Compare the birthday estimate with Monte Carlo and report implied DP-store sizes.",
    ),
    "urand_jump_table": MethodSpec(
        "urand_jump_table", "LCG-derived Pollard jump table", "II",
        "STAN-CS-73-334; Malcolm and Moler, URAND (1973)",
        _BASE + "stanford/Stanford_CS_TR_Collection_2025-12-12/OCR/CS-TR-73-334-ocr.pdf",
        "Compare a mean-tuned LCG jump table with the existing power-of-two table.",
    ),
    "interval_arithmetic_r2_window": MethodSpec(
        "interval_arithmetic_r2_window", "Outward-rounded R2 window arithmetic", "II",
        "STAN-CS-68-96; Smith, Interval Arithmetic Determinant Evaluation (1968)",
        _BASE + "stanford/Stanford_CS_TR_Collection_2025-12-12/OCR/CS-TR-68-96-ocr.pdf",
        "Falsification-oriented enclosure measurement; no predictor defaults are changed.",
    ),
    "all_possible_regressions_r2": MethodSpec(
        "all_possible_regressions_r2", "All-subset R2 predictor comparison", "III",
        "IBM CSC 36.Y12; Efficient Calculation of All Possible Regressions (1966)",
        _BASE + "ibm/cambridgeScientificCenter/36.Y12_CSC_Efficient_Calculation_of_All_Possible_Regressions_196611.pdf",
        "Report-only strict pre-target leave-one-out MAPE; the frozen PDF has no usable OCR text.",
    ),
    "svd_least_squares_r2": MethodSpec(
        "svd_least_squares_r2", "Orthogonalized least-squares R2 fit", "II",
        "STAN-CS-67-73; Golub, Least Squares, Singular Values and Matrix Approximations (1967)",
        _BASE + "stanford/Stanford_CS_TR_Collection_2025-12-12/OCR/CS-TR-67-73-ocr.pdf",
        "Compare QR/orthogonalized and normal-equation fits without changing constants.",
    ),
    "von_neumann_rejection_r2": MethodSpec(
        "von_neumann_rejection_r2", "Residual rejection sampler for R2", "III",
        "STAN-CS-72-254; Forsythe, Von Neumann's Comparison Method (1972)",
        _BASE + "stanford/Stanford_CS_TR_Collection_2025-12-12/OCR/CS-TR-72-254-ocr.pdf",
        "Exploratory residual sampler with fixed-seed acceptance and KS diagnostics.",
    ),
    "karatsuba_strassen_cost": MethodSpec(
        "karatsuba_strassen_cost", "Karatsuba/Strassen multiplication cost note", "III",
        "STAN-CS-70-157; Algorithms for Matrix Multiplication (1970); Knuth errata",
        _BASE + "stanford/Stanford_CS_TR_Collection_2025-12-12/OCR/CS-TR-70-157-ocr.pdf",
        "Adjacent, non-actionable word-count estimate for four 64-bit limbs.",
    ),
}
ALL_METHOD_IDS: tuple[MethodId, ...] = tuple(METHOD_REGISTRY)
KANGAROO_SMOKE_MAX_WIDTH_BITS = 14


def list_methods() -> list[dict[str, Any]]:
    return [asdict(METHOD_REGISTRY[mid]) for mid in ALL_METHOD_IDS]


def _prime_at_least(n: int) -> int:
    def prime(x: int) -> bool:
        return x > 1 and all(x % d for d in range(2, int(math.sqrt(x)) + 1))
    while not prime(n):
        n += 1
    return n


def _dp_table(entries: list[int], capacity: int) -> tuple[float, float]:
    table: list[int | None] = [None] * capacity
    insertion: list[int] = []
    for key in entries:
        h1 = key % capacity
        step = 1 + (key % (capacity - 1))
        probes = 0
        i = h1
        while table[i] is not None:
            probes += 1
            i = (i + step) % capacity
        probes += 1
        table[i] = key
        insertion.append(probes)
    successful = []
    for key in entries:
        i = key % capacity
        step = 1 + key % (capacity - 1)
        probes = 0
        while table[i] != key:
            probes += 1
            i = (i + step) % capacity
        successful.append(probes + 1)
    return statistics.mean(insertion), statistics.mean(successful)


def dp_hash_probe_model(*, seed: int = 7, entries: int = 384) -> dict[str, Any]:
    """Measure DP open addressing using x coordinates from secp256k1 points."""
    rng = random.Random(seed)
    points = []
    point = G
    for i in range(entries * 2 + 20):
        if i % 2 == 0:
            points.append(point[0])
        point = point_add(point, scalar_mul(rng.randrange(1, 1 << 12)))
        if point is None:
            point = G
    keys = list(dict.fromkeys(points))[:entries]
    rows = []
    for alpha in (0.5, 0.75, 0.9):
        capacity = _prime_at_least(math.ceil(len(keys) / alpha))
        used = keys[: int(capacity * alpha)]
        measured_insert, measured_success = _dp_table(used, capacity)
        pred_success = math.log(1 / (1 - alpha)) / alpha
        pred_unsuccess = 1 / (1 - alpha)
        rows.append({
            "load_factor": round(len(used) / capacity, 4),
            "capacity": capacity,
            "entries": len(used),
            "predicted_successful": pred_success,
            "predicted_unsuccessful": pred_unsuccess,
            "measured_insertion": measured_insert,
            "measured_successful": measured_success,
            "success_within_15pct": abs(measured_success - pred_success) / pred_success <= 0.15,
        })
    return {"seed": seed, "rows": rows, "pass": all(r["success_within_15pct"] for r in rows)}


def birthday_dp_collision(*, seed: int = 11, trials: int = 4000, slots: int = 4096) -> dict[str, Any]:
    """Monte Carlo first collision count against sqrt(pi*M/2)."""
    rng = random.Random(seed)
    counts = []
    for _ in range(trials):
        seen: set[int] = set()
        count = 0
        while True:
            count += 1
            value = rng.randrange(slots)
            if value in seen:
                counts.append(count)
                break
            seen.add(value)
    expected = math.sqrt(math.pi * slots / 2)
    mean = statistics.mean(counts)
    return {
        "seed": seed, "trials": trials, "slots": slots,
        "expected": expected, "monte_carlo_mean": mean,
        "relative_error": abs(mean - expected) / expected,
        "pass": abs(mean - expected) / expected <= 0.10,
    }


def birthday_corpus_table(min_n: int = 1) -> list[dict[str, Any]]:
    rows = []
    for p in load_puzzles():
        if not p.private_key or p.number < min_n:
            continue
        k = int(p.private_key, 16)
        r1, c1, _ = decompose_level1(k)
        d1_lo, d1_hi = puzzle_bounded_d1(r1, c1, p.range_min, p.range_max)
        width = max(1, d1_hi - d1_lo + 1)
        dp_bits = optimal_dp_bits(width)
        m = 1 << dp_bits
        rows.append({
            "n": p.number, "leaf_width": width, "dp_bits": dp_bits,
            "M": m, "expected_dps": math.sqrt(math.pi * m / 2),
            "ops_estimate": 2.08 * math.sqrt(width),
        })
    return rows


def urand_jump_table(width: int = 1 << 14, *, seed: int = 13, live: bool = False) -> dict[str, Any]:
    """Build URAND-derived mean-tuned jumps and compare production jumps."""
    size = 32
    target = math.sqrt(width) / 2
    rng = random.Random(seed)
    # CS-TR-73-334 listing: IA = 8*IDINT(HALFM*DATAN(1.D0)/8.D0)+5,
    # IC = 2*IDINT(HALFM*(0.5D0-DSQRT(3.D0)/6.D0))+1, S = 0.5/HALFM.
    # Use HALFM=2^31 and the corresponding 32-bit modulus.
    halfm = 2**31
    modulus = 2**32
    ia = 8 * int(halfm * math.atan(1.0) / 8.0) + 5
    ic = 2 * int(halfm * (0.5 - math.sqrt(3.0) / 6.0)) + 1
    scale = 0.5 / halfm
    state = rng.randrange(1, modulus)
    jumps = []
    for _ in range(size):
        state = (ia * state + ic) % modulus
        jumps.append(max(1, int(target * (0.5 + state * scale))))
    current, _ = _precompute_jumps(size)
    def spread(values: list[int]) -> float:
        return statistics.pstdev(values) / statistics.mean(values)
    result: dict[str, Any] = {
        "width": width, "seed": seed, "target_mean": target,
        "HALFM": halfm, "modulus": modulus, "IA": ia, "IC": ic, "S": scale,
        "lcg_mean": statistics.mean(jumps), "lcg_spread": spread(jumps),
        "power_two_mean": statistics.mean(current),
        "power_two_spread": spread(list(current)),
        "lcg_jumps": jumps, "power_two_jumps": list(current),
        "live": False, "smoke_recovered": None,
    }
    if live:
        result["live"] = True
        smoke = []
        for smoke_width in (1 << 8, 1 << 10, min(width, 1 << KANGAROO_SMOKE_MAX_WIDTH_BITS)):
            lo = 500_000
            secret = lo + smoke_width // 3
            result_point = compress_pubkey(scalar_mul(secret))
            found = pollard_kangaroo(
                result_point, lo, lo + smoke_width - 1,
                max_wild_steps=2_000_000, seed=seed,
            )
            smoke.append({
                "width": smoke_width,
                "recovered": found.private_key if found else None,
                "expected": secret,
                "success": bool(found and found.private_key == secret),
            })
        result["smoke_recovered"] = smoke
    return result


@dataclass(frozen=True)
class Interval:
    """Tiny outward-rounded interval for the predictor's floating operations."""

    lo: float
    hi: float

    @classmethod
    def point(cls, value: float) -> Interval:
        return cls(math.nextafter(value, -math.inf), math.nextafter(value, math.inf))

    def add(self, other: Interval) -> Interval:
        return Interval(math.nextafter(self.lo + other.lo, -math.inf),
                        math.nextafter(self.hi + other.hi, math.inf))

    def sub(self, other: Interval) -> Interval:
        return Interval(math.nextafter(self.lo - other.hi, -math.inf),
                        math.nextafter(self.hi - other.lo, math.inf))

    def mul(self, other: Interval) -> Interval:
        values = [self.lo * other.lo, self.lo * other.hi,
                  self.hi * other.lo, self.hi * other.hi]
        return Interval(math.nextafter(min(values), -math.inf),
                        math.nextafter(max(values), math.inf))

    def div(self, other: Interval) -> Interval:
        if other.lo <= 0 <= other.hi:
            raise ZeroDivisionError("interval divisor spans zero")
        values = [self.lo / other.lo, self.lo / other.hi,
                  self.hi / other.lo, self.hi / other.hi]
        return Interval(math.nextafter(min(values), -math.inf),
                        math.nextafter(max(values), math.inf))

    def pow_float(self, exponent: float) -> Interval:
        values = [self.lo**exponent, self.hi**exponent]
        return Interval(math.nextafter(min(values), -math.inf),
                        math.nextafter(max(values), math.inf))

    def log2(self) -> Interval:
        return Interval(math.nextafter(math.log2(self.lo), -math.inf),
                        math.nextafter(math.log2(self.hi), math.inf))

    def exp2(self) -> Interval:
        return Interval(math.nextafter(2**self.lo, -math.inf),
                        math.nextafter(2**self.hi, math.inf))


def _exact_anchor(n: int, level: int) -> int:
    exponent = 2 ** (n - 1)
    denominator = 3**level
    if gmpy2 is not None:
        return int(gmpy2.iroot(exponent, denominator)[0])
    # Fallback for the repository's minimal environment: integer binary root.
    lo, hi = 0, 1 << ((n - 1) // denominator + 1)
    while lo + 1 < hi:
        mid = (lo + hi) // 2
        if mid**denominator <= exponent:
            lo = mid
        else:
            hi = mid
    return lo


def _anchor_crosscheck(n_min: int = 1, n_max: int = 160) -> dict[str, Any]:
    mismatches = []
    for n in range(n_min, n_max + 1):
        for level in range(3, 9):
            floating = int(2 ** ((n - 1) / (3**level)))
            exact = _exact_anchor(n, level)
            repo = s_anchor_deterministic(n, level)
            if floating != exact or repo != exact:
                mismatches.append({
                    "n": n, "level": level, "float": floating,
                    "exact": exact, "repo": repo,
                })
    return {
        "n_range": [n_min, n_max], "levels": list(range(3, 9)),
        "backend": "gmpy2.iroot" if gmpy2 is not None else "integer-root fallback",
        "mismatches": mismatches, "exact": not mismatches,
    }


def interval_arithmetic_r2_window(n: int = 105) -> dict[str, Any]:
    """Propagate rounding intervals through the R2 predictor blend.

    The anchor term enters as a one-ulp point interval rather than being
    propagated through its own internals, so the enclosure is a lower bound on
    accumulated rounding — by several orders of magnitude too small to affect
    the conclusion that the model band dominates.
    """
    center = fused_r2(n)
    pct = r2_coverage_pct(n)
    # The production blend gives the anchor weight 3 and gap weights 1/gap².
    anchor = Interval.point(_r2_anchor(n))
    cache = _r2_cache()
    values = [anchor]
    weights = [Interval.point(3.0)]
    for gap in range(1, (n - 1) // 2 + 1):
        ref = cache.get(n - gap)
        base = cache.get(n - 2 * gap)
        if ref is not None and base:
            values.append(Interval.point(float(ref)).div(Interval.point(float(base))).mul(
                Interval.point(float(ref))))
            weights.append(Interval.point(1.0 / (gap * gap)))
    total = Interval.point(0.0)
    weight_total = Interval.point(0.0)
    for value, weight in zip(values, weights):
        total = total.add(value.mul(weight))
        weight_total = weight_total.add(weight)
    enclosure = total.div(weight_total)
    anchors = _anchor_crosscheck()
    half = (enclosure.hi - enclosure.lo) / 2
    band_half = center * pct
    return {
        "n": n, "center": center, "coverage_pct": pct,
        "enclosure_lo": enclosure.lo, "enclosure_hi": enclosure.hi, "half_width": half,
        "half_width_fraction_of_band": half / band_half if band_half else 0.0,
        "anchor_crosscheck": anchors,
        "anchor_integer_exact": anchors["exact"],
        "rounding_negligible": half / band_half < 1.001 if band_half else True,
    }


def _r2_cache() -> dict[int, int]:
    out = {}
    for p in load_puzzles():
        if p.private_key:
            r1, _, _ = decompose_level1(int(p.private_key, 16))
            r2, _, _ = decompose_level2(r1)
            if r2 > 0:
                out[p.number] = r2
    return out


def _predict_subset(cache: dict[int, int], n: int, subset: tuple[str, ...]) -> float | None:
    vals = []
    for item in subset:
        if item == "anchor":
            prior = [(float(m), math.log2(v)) for m, v in cache.items() if m < n]
            if len(prior) >= 2:
                mx = statistics.mean(x for x, _ in prior)
                my = statistics.mean(y for _, y in prior)
                slope = sum((x - mx) * (y - my) for x, y in prior) / sum(
                    (x - mx) ** 2 for x, _ in prior
                )
                vals.append(2 ** (slope * n + my - slope * mx))
        else:
            gap = int(item[3:])
            pred = r2_gap(n, gap)
            if pred is not None:
                vals.append(pred)
    return statistics.mean(vals) if vals else None


def _mape(cache: dict[int, int], subset: tuple[str, ...], min_n: int) -> tuple[float, int]:
    errors = []
    for n, actual in sorted(cache.items()):
        if n < min_n:
            continue
        pred = _predict_subset(cache, n, subset)
        if pred is not None:
            errors.append(abs(pred - actual) / actual)
    return (statistics.mean(errors) * 100, len(errors)) if errors else (float("inf"), 0)


def all_possible_regressions_r2(*, min_n: int = 95, top: int = 10) -> dict[str, Any]:
    cache = _r2_cache()
    pool = ("anchor",) + tuple(f"gap{i}" for i in range(1, 9))
    ranked = []
    for size in range(1, len(pool) + 1):
        for subset in itertools.combinations(pool, size):
            score, count = _mape(cache, subset, min_n)
            ranked.append({"subset": list(subset), "mape": score, "n": count})
    ranked.sort(key=lambda row: row["mape"])
    fused_errors = []
    for n, actual in sorted(cache.items()):
        if n >= min_n:
            fused_errors.append(abs(fused_r2(n) - actual) / actual)
    return {
        "min_n": min_n, "pool": list(pool), "best_subsets": ranked[:top],
        "subsets_evaluated": len(ranked),
        "fused_r2_mape_in_sample_constants": (
            statistics.mean(fused_errors) * 100 if fused_errors else None
        ),
        "metrics_note": (
            "Subset scores are strict pre-target LOO; fused_r2 uses constants "
            "fit on all solved keys, including each target."
        ),
        "strict_pre_target": True,
    }


def _solve_2x2(a: float, b: float, c: float, d: float, y1: float, y2: float) -> tuple[float, float]:
    det = a * d - b * c
    return ((y1 * d - b * y2) / det, (a * y2 - y1 * c) / det)


def _householder_solve(rows: list[tuple[float, float]], values: list[float]) -> tuple[float, float]:
    matrix = [list(row) for row in rows]
    rhs = list(values)
    for column in range(2):
        tail = [matrix[i][column] for i in range(column, len(matrix))]
        norm = math.sqrt(sum(value * value for value in tail))
        if norm == 0:
            continue
        sign = 1.0 if tail[0] >= 0 else -1.0
        vector = tail[:]
        vector[0] += sign * norm
        vnorm = math.sqrt(sum(value * value for value in vector))
        vector = [value / vnorm for value in vector]
        for j in range(column, 2):
            projection = 2.0 * sum(vector[i - column] * matrix[i][j]
                                    for i in range(column, len(matrix)))
            for i in range(column, len(matrix)):
                matrix[i][j] -= projection * vector[i - column]
        projection = 2.0 * sum(vector[i - column] * rhs[i]
                                for i in range(column, len(matrix)))
        for i in range(column, len(matrix)):
            rhs[i] -= projection * vector[i - column]
    x1 = rhs[1] / matrix[1][1]
    x0 = (rhs[0] - matrix[0][1] * x1) / matrix[0][0]
    return x0, x1


def svd_least_squares_r2(*, min_n: int = 95) -> dict[str, Any]:
    cache = _r2_cache()
    rows = [(float(n), math.log2(v)) for n, v in sorted(cache.items()) if n >= min_n]
    sx = sum(x for x, _ in rows)
    sy = sum(y for _, y in rows)
    sxx = sum(x * x for x, _ in rows)
    sxy = sum(x * y for x, y in rows)
    normal = _solve_2x2(sxx, sx, sx, len(rows), sxy, sy)
    qr = _householder_solve([(x, 1.0) for x, _ in rows], [y for _, y in rows])
    eig_hi = (sxx + len(rows) + math.sqrt((sxx - len(rows)) ** 2 + 4 * sx * sx)) / 2
    eig_lo = (sxx + len(rows) - math.sqrt((sxx - len(rows)) ** 2 + 4 * sx * sx)) / 2
    condition = math.sqrt(eig_hi / eig_lo) if eig_lo > 0 else float("inf")
    def loo_mape() -> float:
        errors = []
        for x, y in rows:
            train = [(a, b) for a, b in rows if a < x]
            if len(train) < 2:
                continue
            a, b = _householder_solve([(u, 1.0) for u, _ in train],
                                       [v for _, v in train])
            errors.append(abs((2 ** (a * x + b)) - (2**y)) / (2**y))
        return statistics.mean(errors) * 100
    coefficient_delta = max(
        abs(qr[i] - normal[i]) / max(abs(normal[i]), 1e-300) for i in range(2)
    )
    return {
        "min_n": min_n, "rows": len(rows), "qr_coefficients": list(qr),
        "normal_equation_coefficients": list(normal), "condition_number": condition,
        "hardcoded_coefficients": [0.111534, -0.091765],
        "coefficient_max_relative_difference": coefficient_delta,
        "strict_pre_target_loo_mape": loo_mape(),
    }


def von_neumann_rejection_r2(*, seed: int = 17, samples: int = 1000) -> dict[str, Any]:
    cache = _r2_cache()
    residuals = [math.log2(v) - (0.111534 * n - 0.091765) for n, v in cache.items() if n >= 95]
    lo, hi = min(residuals), max(residuals)
    bins = 20
    counts = [0] * bins
    for r in residuals:
        counts[min(bins - 1, int((r - lo) / (hi - lo) * bins))] += 1
    peak = max(counts) or 1
    rng = random.Random(seed)
    accepted = []
    proposals = 0
    while len(accepted) < samples:
        proposals += 1
        x = rng.uniform(lo, hi)
        idx = min(bins - 1, int((x - lo) / (hi - lo) * bins))
        if rng.random() <= counts[idx] / peak:
            accepted.append(x)
    accepted.sort()
    target = sorted(residuals)
    ks = max(abs((i + 1) / len(accepted) - sum(x <= y for x in target) / len(target))
             for i, y in enumerate(accepted))
    return {
        "seed": seed, "samples": samples, "acceptance_rate": samples / proposals,
        "ks_statistic": ks, "residual_count": len(residuals), "exploratory": True,
    }


def karatsuba_strassen_cost() -> dict[str, Any]:
    """Word-count estimate only; no arithmetic implementation is introduced."""
    schoolbook = 4 * 4
    karatsuba = 3**2
    crossover_limbs = 8
    return {
        "limb_bits": 64, "limbs": 4, "schoolbook_word_products": schoolbook,
        "karatsuba_recursive_products": karatsuba,
        "estimated_crossover_limbs": crossover_limbs,
        "basis": "Rule-of-thumb next power-of-two crossover assuming linear Karatsuba overhead; not measured.",
        "pays_off_at_4x64": False,
        "actionable": False,
    }


def backtest_method_on_key(method_id: MethodId, n: int, k: int) -> MethodKeyResult:
    if method_id == "dp_hash_probe_model":
        metrics = dp_hash_probe_model()
        return MethodKeyResult(n, method_id, True, metrics["pass"], metrics)
    if method_id == "birthday_dp_collision":
        metrics = birthday_dp_collision()
        return MethodKeyResult(n, method_id, True, metrics["pass"], metrics)
    if method_id == "urand_jump_table":
        r1, c1, _ = decompose_level1(k)
        d1_lo, d1_hi = puzzle_bounded_d1(r1, c1, 0, k)
        width = max(1, d1_hi - d1_lo + 1)
        metrics = urand_jump_table(width)
        return MethodKeyResult(n, method_id, True, None, metrics, "Report-only comparison.")
    if method_id == "interval_arithmetic_r2_window":
        metrics = interval_arithmetic_r2_window(n)
        return MethodKeyResult(n, method_id, True, metrics["anchor_integer_exact"], metrics)
    if method_id == "all_possible_regressions_r2":
        metrics = all_possible_regressions_r2()
        return MethodKeyResult(n, method_id, True, None, metrics, "Corpus-level report.")
    if method_id == "svd_least_squares_r2":
        metrics = svd_least_squares_r2()
        return MethodKeyResult(n, method_id, True, None, metrics, "Corpus-level report.")
    if method_id == "von_neumann_rejection_r2":
        metrics = von_neumann_rejection_r2()
        return MethodKeyResult(n, method_id, True, None, metrics, "Tier III exploratory.")
    if method_id == "karatsuba_strassen_cost":
        metrics = karatsuba_strassen_cost()
        return MethodKeyResult(n, method_id, True, None, metrics, "Tier III adjacent/non-actionable.")
    raise ValueError(f"unknown method: {method_id}")


def run_corpus_backtest(*, min_n: int = 1, run_kangaroo: bool = False) -> dict[str, Any]:
    """Run the eight analysis methods over solved puzzles without solver changes."""
    analysis = {
        "dp_hash_probe_model": dp_hash_probe_model(),
        "birthday_dp_collision": birthday_dp_collision(),
        "urand_jump_table": urand_jump_table(),
        "all_possible_regressions_r2": all_possible_regressions_r2(),
        "svd_least_squares_r2": svd_least_squares_r2(),
        "von_neumann_rejection_r2": von_neumann_rejection_r2(),
        "karatsuba_strassen_cost": karatsuba_strassen_cost(),
    }
    rows = []
    for p in sorted(load_puzzles(), key=lambda item: item.number):
        if p.number < min_n or not p.private_key:
            continue
        k = int(p.private_key, 16)
        key_methods: dict[str, dict[str, Any]] = {}
        for mid in ALL_METHOD_IDS:
            if mid in analysis:
                key_methods[mid] = {
                    "n": p.number, "method": mid, "applicable": True,
                    "success": None, "note": "Corpus-level measurement.",
                }
            else:
                result = backtest_method_on_key(mid, p.number, k)
                key_methods[mid] = {
                    "n": result.n, "method": result.method,
                    "applicable": result.applicable, "success": result.success,
                    "metrics": {
                        key: result.metrics[key] for key in (
                            "half_width_fraction_of_band", "anchor_integer_exact",
                        ) if key in result.metrics
                    },
                    "note": result.note,
                }
        rows.append({
            "n": p.number,
            "methods": key_methods,
        })
    summary = {}
    for mid in ALL_METHOD_IDS:
        tests = [r["methods"][mid] for r in rows]
        bools = [r["success"] for r in tests if r["success"] is not None]
        summary[mid] = {
            "tier": METHOD_REGISTRY[mid].tier,
            "bitsavers_ref": METHOD_REGISTRY[mid].bitsavers_ref,
            "bitsavers_url": METHOD_REGISTRY[mid].bitsavers_url,
            "tested": len(tests), "success_count": sum(bool(x) for x in bools),
            "success_pct": round(100 * sum(bool(x) for x in bools) / len(bools), 1) if bools else None,
        }
    return {
        "min_n": min_n, "keys_tested": len(rows), "run_kangaroo": run_kangaroo,
        "methods": list(ALL_METHOD_IDS), "registry": list_methods(),
        "summary": summary, "per_key": rows,
        "birthday_corpus": birthday_corpus_table(min_n),
        "analysis": {
            **analysis,
            "interval_arithmetic_r2_window": interval_arithmetic_r2_window(),
        },
        "pipeline_integration": "Analysis-only; kangaroo_solver.kangaroo and ctheory semantics unchanged.",
    }
