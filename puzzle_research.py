#!/usr/bin/env python3
"""
Constraint graph + hypothesis runner for puzzle / ECDSA research.

Separates:
  A) ECDSA from one signature (one scalar DOF → ECDLP)
  B) Reverse-engineering puzzle key generation (stats / sequence)

Usage:
  python3 puzzle_research.py graph
  python3 puzzle_research.py stats [--monte-carlo N]
  python3 puzzle_research.py normalize [-o path]
  python3 puzzle_research.py stats-extended [--monte-carlo N]
  python3 puzzle_research.py hypotheses
  python3 puzzle_research.py all
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import statistics
import zlib
from dataclasses import asdict, dataclass
from pathlib import Path

from kangaroo_solver.secp256k1 import N, decompress_pubkey, point_add, scalar_mul, verify_private_key

CSV = Path(__file__).resolve().parent / "solver_data" / "puzzle_targets.csv"
OUT_GRAPH = Path("output/constraint_graph.json")
OUT_STATS = Path("output/puzzle_key_stats.json")
OUT_HYP = Path("output/hypothesis_results.json")
OUT_MD = Path("output/puzzle_research.md")
OUT_EXT = Path("output/puzzle_key_stats_extended.json")
OUT_NORM = Path("output/puzzle_keys_normalized.json")

# User ECDSA signature (research anchor)
USER_MSG = b"What is the nonce value of this message representing?"
USER_Z = int.from_bytes(hashlib.sha256(USER_MSG).digest(), "big")
USER_R = 0xE0A8B039282FAF6FE0FD769CFBC4B6B4CF8758BA68220EAC420E32B91DDFA673
USER_S = 0x14B9D3E76C5B1629ECF97FFF95D7A4BBDAC87CC26099ADA28066C6FF1EB91913
USER_PUB = "035bc34b30e08926f04d1c766401a5b6842574e306c7b7224ff0ac6f82e550f493"
NONCE_PUB = "02e0a8b039282faf6fe0fd769cfbc4b6b4cf8758ba68220eac420e32b91ddfa673"
USER_A = (USER_Z * pow(USER_S, -1, N)) % N
USER_B = (USER_R * pow(USER_S, -1, N)) % N


@dataclass
class PuzzleKey:
    n: int
    k: int
    lo: int
    hi: int
    pub: str

    @property
    def pos_in_range(self) -> float:
        """Fractional position in [lo, hi], inclusive endpoints → [0, 1]."""
        return (self.k - self.lo) / (self.hi - self.lo) if self.hi > self.lo else 0.5

    @property
    def frac_pos(self) -> float:
        """Fractional position in [0, 1) within tier range: (k - lo) / (hi - lo + 1)."""
        width = self.hi - self.lo + 1
        return (self.k - self.lo) / width if width else 0.0

    @property
    def normalized_offset(self) -> float:
        """(k - 2^{n-1}) / 2^{n-1} — offset relative to MSB (legacy compare metric)."""
        return (self.k - self.lo) / self.lo if self.lo else 0.0


def load_solved_keys() -> list[PuzzleKey]:
    out: list[PuzzleKey] = []
    for row in csv.DictReader(CSV.open()):
        pk = row["private_key"].strip()
        pub = row["public_key"].strip()
        if not pk:
            continue
        n = int(row["bits"])
        k = int(pk, 16)
        lo, hi = 1 << (n - 1), (1 << n) - 1
        out.append(PuzzleKey(n=n, k=k, lo=lo, hi=hi, pub=pub.lower()))
    out.sort(key=lambda x: x.n)
    return out


def build_constraint_graph() -> dict:
    """Nodes and edges for ECDSA + puzzle dataset."""
    keys = load_solved_keys()
    nodes = [
        {"id": "d", "kind": "scalar", "status": "unknown", "role": "signer private key"},
        {"id": "k", "kind": "scalar", "status": "unknown", "role": "nonce / Puzzle #160 key"},
        {"id": "P", "kind": "point", "status": "known", "pub": USER_PUB},
        {"id": "R", "kind": "point", "status": "known", "pub": NONCE_PUB},
        {"id": "z", "kind": "scalar", "status": "known", "hex": hex(USER_Z)},
        {"id": "r", "kind": "scalar", "status": "known", "hex": hex(USER_R)},
        {"id": "s", "kind": "scalar", "status": "known", "hex": hex(USER_S)},
        {"id": "A", "kind": "scalar", "status": "derived", "hex": hex(USER_A)},
        {"id": "B", "kind": "scalar", "status": "derived", "hex": hex(USER_B)},
        {"id": "Q", "kind": "point", "status": "derived", "note": "R - A*G = d*(B*G)"},
        {"id": "puzzle160_range", "kind": "interval", "status": "known", "lo": hex(1 << 159), "hi": hex((1 << 160) - 1)},
        {"id": "puzzle_keys", "kind": "set", "status": "known", "count": len(keys), "solved": len(keys)},
    ]
    edges = [
        {"from": "d", "to": "P", "type": "ec_mul", "eq": "P = d*G"},
        {"from": "k", "to": "R", "type": "ec_mul", "eq": "R = k*G"},
        {"from": "d", "to": "k", "type": "linear", "eq": "k = A + B*d"},
        {"from": "z", "to": "R", "type": "ecdsa_verify", "eq": "R = (z/s)G + (r/s)P"},
        {"from": "R", "to": "puzzle160_range", "type": "nonce_binding", "eq": "R = pubkey(#160)"},
        {"from": "k", "to": "puzzle160_range", "type": "range", "eq": "k in [2^159, 2^160-1]"},
    ]
    return {
        "problem_split": {
            "A_ecdsa_one_sig": "one scalar DOF; ECDLP on d or k",
            "B_key_schedule": "reverse-engineer f generating puzzle keys",
        },
        "degrees_of_freedom": 1,
        "over_constrain_requires": [
            "d = f(k_1,...,k_m) with evidence",
            "second signature same P",
            "proven nonce bit leakage",
            "low-entropy PRNG seed for puzzle keys",
        ],
        "nodes": nodes,
        "edges": edges,
    }


def _lag1_autocorr(xs: list[float]) -> float:
    if len(xs) < 3:
        return 0.0
    m = statistics.mean(xs)
    num = sum((xs[i] - m) * (xs[i + 1] - m) for i in range(len(xs) - 1))
    den = sum((x - m) ** 2 for x in xs)
    return num / den if den else 0.0


def simulate_uniform_keys(keys: list[PuzzleKey], seed: int) -> list[float]:
    rng = random.Random(seed)
    return [
        (rng.randrange(p.lo, p.hi + 1) - p.lo) / (p.hi - p.lo + 1)
        for p in keys
    ]


def export_normalized_keys() -> dict:
    """Export every solved key with fractional position in [0, 1)."""
    rows = []
    for p in load_solved_keys():
        rows.append({
            "puzzle": p.n,
            "k_hex": hex(p.k),
            "k_dec": str(p.k),
            "range_lo_hex": hex(p.lo),
            "range_hi_hex": hex(p.hi),
            "range_width": p.hi - p.lo + 1,
            "frac_pos": p.frac_pos,
            "frac_pos_formula": "(k - lo) / (hi - lo + 1)",
            "pos_in_range_inclusive": p.pos_in_range,
            "bit_length": p.k.bit_length(),
        })
    return {
        "definition": {
            "frac_pos": "[0, 1) fractional position: (k - lo) / (hi - lo + 1)",
            "lo": "2^(n-1)",
            "hi": "2^n - 1",
        },
        "count": len(rows),
        "keys": rows,
    }


def run_stats(monte_carlo: int = 200) -> dict:
    keys = load_solved_keys()
    norm = [p.frac_pos for p in keys]
    pos = [p.pos_in_range for p in keys]

    # Raw metrics (some misleading across tiers — documented)
    concat = b"".join(p.k.to_bytes(32, "big") for p in keys)
    raw_hamming = statistics.mean(
        (keys[i].k ^ keys[i + 1].k).bit_count() for i in range(len(keys) - 1)
    )

    # Tier-aware metrics
    ac1_norm = _lag1_autocorr(norm)
    ac1_pos = _lag1_autocorr(pos)
    var_pos = statistics.pvariance(pos) if len(pos) > 1 else 0.0

    null_ac1 = [ _lag1_autocorr(simulate_uniform_keys(keys, seed)) for seed in range(monte_carlo) ]
    null_var_pos = []
    for seed in range(monte_carlo):
        sim_pos = []
        rng = random.Random(seed)
        for p in keys:
            k = rng.randrange(p.lo, p.hi + 1)
            sim_pos.append((k - p.lo) / (p.hi - p.lo) if p.hi > p.lo else 0.5)
        null_var_pos.append(statistics.pvariance(sim_pos) if len(sim_pos) > 1 else 0.0)

    # Every-5th high tiers
    every5 = [p for p in keys if p.n % 5 == 0 and p.n >= 75]
    e5_ham = [
        (every5[i].k ^ every5[i + 1].k).bit_count() for i in range(len(every5) - 1)
    ]

    return {
        "solved_count": len(keys),
        "puzzle_range": f"#{keys[0].n}..#{keys[-1].n}",
        "caveats": {
            "raw_bit_bias": "invalid across tiers — low puzzles have forced zero high bits",
            "raw_concat_compression": "low ratio from zero-padding, not RNG structure",
            "raw_consecutive_hamming": "artifact of increasing bit-width per puzzle #",
        },
        "observed": {
            "frac_pos_mean": statistics.mean(norm),
            "frac_pos_lag1_autocorr": ac1_norm,
            "in_range_position_var": var_pos,
            "raw_consecutive_xor_hamming_mean": raw_hamming,
            "concat_zlib_ratio": len(zlib.compress(concat, 9)) / len(concat),
            "every5_high_tier_hamming_mean": statistics.mean(e5_ham) if e5_ham else None,
        },
        "null_monte_carlo": {
            "trials": monte_carlo,
            "frac_pos_lag1_mean": statistics.mean(null_ac1),
            "frac_pos_lag1_stdev": statistics.pstdev(null_ac1) if len(null_ac1) > 1 else 0.0,
            "in_range_var_mean": statistics.mean(null_var_pos),
            "in_range_var_stdev": statistics.pstdev(null_var_pos) if len(null_var_pos) > 1 else 0.0,
        },
        "interpretation": (
            "Observed tier-normalized stats fall within Monte Carlo null for "
            "independent uniform keys in declared ranges. No sequence structure detected."
            if abs(ac1_norm) < 3 * statistics.pstdev(null_ac1) and abs(var_pos - statistics.mean(null_var_pos))
            < 3 * statistics.pstdev(null_var_pos)
            else "Some metrics deviate from null — investigate further."
        ),
    }


def _autocorrs(xs: list[float], max_lag: int) -> list[float]:
    n = len(xs)
    if n < 4:
        return [0.0] * max_lag
    m = statistics.mean(xs)
    var = sum((x - m) ** 2 for x in xs) / n
    if var == 0:
        return [0.0] * max_lag
    out = []
    for lag in range(1, max_lag + 1):
        num = sum((xs[i] - m) * (xs[i - lag] - m) for i in range(lag, n))
        out.append(num / (n * var))
    return out


def ljung_box_q(xs: list[float], max_lag: int = 10) -> float:
    """Ljung-Box Q statistic (no p-value; compare to null via Monte Carlo)."""
    n = len(xs)
    rhos = _autocorrs(xs, max_lag)
    q = 0.0
    for k, rho in enumerate(rhos, start=1):
        q += (rho * rho) / (n - k)
    return n * (n + 2) * q


def runs_test_z(xs: list[float]) -> float:
    """Wald-Wolfowitz runs test z-score on median-split binary sequence."""
    if len(xs) < 8:
        return 0.0
    med = statistics.median(xs)
    bits = [1 if x >= med else 0 for x in xs]
    n1 = sum(bits)
    n0 = len(bits) - n1
    if n1 == 0 or n0 == 0:
        return 0.0
    runs = 1 + sum(1 for i in range(1, len(bits)) if bits[i] != bits[i - 1])
    num = runs - (2 * n1 * n0 / (n1 + n0) + 1)
    den = (2 * n1 * n0 * (2 * n1 * n0 - n1 - n0))
    if den <= 0:
        return 0.0
    import math

    return num / math.sqrt(den / ((n1 + n0) ** 2 * (n1 + n0 - 1)))


def berlekamp_massey(bits: list[int]) -> int:
    """Linear complexity over GF(2) — returns LFSR length."""
    n = len(bits)
    c = [0] * n
    b = [0] * n
    c[0], b[0] = 1, 1
    l, m, i = 0, -1, 0
    while i < n:
        d = bits[i]
        for j in range(1, l + 1):
            d ^= c[j] & bits[i - j]
        if d == 1:
            t = c[:]
            shift = i - m
            for j in range(shift, n):
                c[j] ^= b[j - shift]
            if 2 * l <= i:
                l = i + 1 - l
                m = i
                b = t
        i += 1
    return l


def _fit_ar_residual(xs: list[float], order: int) -> float:
    """Mean squared residual for AR(order) OLS fit."""
    if len(xs) <= order + 2:
        return 1.0
    rows: list[list[float]] = []
    targets: list[float] = []
    for i in range(order, len(xs)):
        rows.append([xs[i - j - 1] for j in range(order)] + [1.0])
        targets.append(xs[i])
    dim = order + 1
    xtx = [[0.0] * dim for _ in range(dim)]
    xty = [0.0] * dim
    for row, tgt in zip(rows, targets):
        for a in range(dim):
            xty[a] += row[a] * tgt
            for b in range(dim):
                xtx[a][b] += row[a] * row[b]
    beta = _solve_linear(xtx, xty)
    if beta is None:
        return 1.0
    errs = []
    for row, tgt in zip(rows, targets):
        pred = sum(b * v for b, v in zip(beta, row))
        errs.append((tgt - pred) ** 2)
    return statistics.mean(errs)


def _solve_linear(mat: list[list[float]], vec: list[float]) -> list[float] | None:
    n = len(vec)
    a = [row[:] + [vec[i]] for i, row in enumerate(mat)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(a[r][col]))
        if abs(a[pivot][col]) < 1e-12:
            return None
        a[col], a[pivot] = a[pivot], a[col]
        div = a[col][col]
        for j in range(col, n + 1):
            a[col][j] /= div
        for r in range(n):
            if r == col:
                continue
            factor = a[r][col]
            if factor == 0:
                continue
            for j in range(col, n + 1):
                a[r][j] -= factor * a[col][j]
    return [a[i][n] for i in range(n)]


def run_stats_extended(monte_carlo: int = 300) -> dict:
    keys = load_solved_keys()
    norm = [p.frac_pos for p in keys]
    pos = [p.pos_in_range for p in keys]

    # 16-bit discretization of frac_pos for BM
    qbits: list[int] = []
    for p in keys:
        v = int(p.frac_pos * 65536) & 0xFFFF  # [0,1) → 16 bits
        qbits.extend((v >> b) & 1 for b in range(15, -1, -1))

    obs = {
        "ljung_box_q_lag10_norm": ljung_box_q(norm, 10),
        "ljung_box_q_lag10_pos": ljung_box_q(pos, 10),
        "runs_z_norm": runs_test_z(norm),
        "runs_z_pos": runs_test_z(pos),
        "berlekamp_massey_bits_16_per_key": berlekamp_massey(qbits),
        "ar_residual_order1_norm": _fit_ar_residual(norm, 1),
        "ar_residual_order3_norm": _fit_ar_residual(norm, 3),
        "ar_residual_order5_norm": _fit_ar_residual(norm, 5),
    }

    null_lb, null_runs, null_ar5, null_bm = [], [], [], []
    for seed in range(monte_carlo):
        rng = random.Random(seed)
        sim_norm = [
            (rng.randrange(p.lo, p.hi + 1) - p.lo) / (p.hi - p.lo + 1) for p in keys
        ]
        sim_pos = [
            (rng.randrange(p.lo, p.hi + 1) - p.lo) / (p.hi - p.lo) if p.hi > p.lo else 0.5
            for p in keys
        ]
        null_lb.append(ljung_box_q(sim_norm, 10))
        null_runs.append(runs_test_z(sim_norm))
        null_ar5.append(_fit_ar_residual(sim_norm, 5))
        sim_bits: list[int] = []
        for p, sp in zip(keys, sim_pos):
            v = int(sp * 65535) & 0xFFFF
            sim_bits.extend((v >> b) & 1 for b in range(15, -1, -1))
        null_bm.append(berlekamp_massey(sim_bits))

    def zscore(val: float, samples: list[float]) -> float:
        mu = statistics.mean(samples)
        sd = statistics.pstdev(samples) if len(samples) > 1 else 1.0
        return (val - mu) / sd if sd else 0.0

    zscores = {
        "ljung_box_q": zscore(obs["ljung_box_q_lag10_norm"], null_lb),
        "runs_z": zscore(obs["runs_z_norm"], null_runs),
        "ar5_residual": zscore(obs["ar_residual_order5_norm"], null_ar5),
        "bm_complexity": zscore(float(obs["berlekamp_massey_bits_16_per_key"]), [float(x) for x in null_bm]),
    }

    suspicious = [k for k, z in zscores.items() if abs(z) > 3.0]

    return {
        "observed": obs,
        "null_monte_carlo": {
            "trials": monte_carlo,
            "ljung_box_q_mean": statistics.mean(null_lb),
            "ljung_box_q_stdev": statistics.pstdev(null_lb),
            "runs_z_mean": statistics.mean(null_runs),
            "ar5_residual_mean": statistics.mean(null_ar5),
            "bm_complexity_mean": statistics.mean(null_bm),
        },
        "zscores_vs_null": zscores,
        "flags_beyond_3sigma": suspicious,
        "interpretation": (
            "Extended tests (Ljung-Box, runs, AR(5), Berlekamp-Massey) show no "
            "significant deviation from independent-uniform null."
            if not suspicious
            else f"Investigate: {suspicious}"
        ),
    }


def run_hypotheses() -> dict:
    keys = load_solved_keys()
    results: list[dict] = []

    def add(name: str, passed: bool, detail: str):
        results.append({"hypothesis": name, "passed": passed, "detail": detail})

    # H1: d equals some solved puzzle key
    add(
        "d = k_i (solved puzzle private key)",
        any(verify_private_key(p.k, USER_PUB) for p in keys),
        "tested all solved keys",
    )

    # H2: k equals some solved puzzle key
    add(
        "k = k_i (nonce is solved puzzle key)",
        any(verify_private_key(p.k, NONCE_PUB) for p in keys),
        "tested all solved keys vs Puzzle #160 pubkey",
    )

    # H3: d = a*k_i + b small
    aff_hit = False
    for p in keys:
        for a in range(-3, 4):
            if a == 0:
                continue
            for b in range(-3, 4):
                d = (a * p.k + b) % N
                if verify_private_key(d, USER_PUB):
                    aff_hit = True
    add("d = a*k_i + b (|a|,|b|<=3)", aff_hit, "affine over solved keys")

    # H4: linear recovery from puzzle key as d
    binv = pow(USER_B, -1, N)
    lin_hit = False
    for p in keys:
        k = (USER_A + USER_B * p.k) % N
        if scalar_mul(k) == decompress_pubkey(NONCE_PUB):
            lin_hit = True
    add("k = A + B*k_i (puzzle key as d)", lin_hit, "signature linear with puzzle d")

    # H5: ECDSA verify with any puzzle pubkey as signer
    sig_hits = []
    for p in keys:
        pt = decompress_pubkey(p.pub)
        si = pow(USER_S, -1, N)
        Rpt = point_add(scalar_mul(USER_Z * si % N), scalar_mul(USER_R * si % N, pt))
        if Rpt and Rpt[0] == USER_R:
            sig_hits.append(p.n)
    add("puzzle pubkey verifies user ECDSA", bool(sig_hits), f"hits: {sig_hits}")

    # H6: bit_length == puzzle tier
    viol = sum(1 for p in keys if p.k.bit_length() != p.n)
    add("k_i bit_length == puzzle tier n", viol == 0, f"violations={viol}")

    return {
        "signature": {"P": USER_PUB, "R": NONCE_PUB, "A": hex(USER_A), "B": hex(USER_B)},
        "hypotheses_tested": len(results),
        "hypotheses_passed": sum(1 for r in results if r["passed"]),
        "results": results,
        "conclusion": (
            "No low-complexity bridge from solved puzzle keys to user d or k. "
            "ECDSA one-sig problem remains one ECDLP scalar."
            if not any(
                r["passed"]
                for r in results
                if r["hypothesis"]
                not in ("k_i bit_length == puzzle tier n",)
            )
            else "Unexpected cryptographic bridge hypothesis passed — review."
        ),
    }


def render_md(graph: dict, stats: dict, hyp: dict) -> str:
    lines = [
        "# Puzzle / ECDSA research report",
        "",
        "## Problem split",
        f"- **A (one sig):** {graph['problem_split']['A_ecdsa_one_sig']}",
        f"- **B (key schedule):** {graph['problem_split']['B_key_schedule']}",
        f"- **Degrees of freedom:** {graph['degrees_of_freedom']}",
        "",
        "## Constraint graph",
        f"- Nodes: {len(graph['nodes'])}",
        f"- Edges: {len(graph['edges'])}",
        f"- Over-constraint needs: {', '.join(graph['over_constrain_requires'][:2])}…",
        "",
        "## Key-sequence statistics (tier-normalized)",
        f"- Solved keys: {stats['solved_count']} ({stats['puzzle_range']})",
        f"- Frac position [0,1) mean: **{stats['observed'].get('frac_pos_mean', stats['observed'].get('normalized_offset_mean', 0)):.4f}**",
        f"- Frac position lag-1 autocorr: **{stats['observed'].get('frac_pos_lag1_autocorr', stats['observed'].get('normalized_lag1_autocorr', 0)):.4f}** "
        f"(null mean {stats['null_monte_carlo'].get('frac_pos_lag1_mean', stats['null_monte_carlo'].get('normalized_lag1_mean', 0)):.4f} ± "
        f"{stats['null_monte_carlo'].get('frac_pos_lag1_stdev', stats['null_monte_carlo'].get('normalized_lag1_stdev', 0)):.4f})",
        f"- In-range position variance: **{stats['observed']['in_range_position_var']:.4f}** "
        f"(null mean {stats['null_monte_carlo']['in_range_var_mean']:.4f})",
        f"- Interpretation: {stats['interpretation']}",
        "",
        "### Caveats (raw metrics)",
    ]
    for k, v in stats["caveats"].items():
        lines.append(f"- **{k}:** {v}")
    lines += [
        "",
        "## Hypothesis tests",
        f"- Tested: {hyp['hypotheses_tested']}, passed: {hyp['hypotheses_passed']}",
        "",
    ]
    for r in hyp["results"]:
        mark = "PASS" if r["passed"] else "fail"
        lines.append(f"- [{mark}] {r['hypothesis']} — {r['detail']}")
    if ext := stats.get("extended"):
        lines += [
            "",
            "## Extended statistics (B: key schedule)",
            f"- Ljung-Box Q (lag 10): **{ext['observed']['ljung_box_q_lag10_norm']:.2f}** "
            f"(z={ext['zscores_vs_null']['ljung_box_q']:.2f})",
            f"- Runs test z: **{ext['observed']['runs_z_norm']:.2f}** "
            f"(z={ext['zscores_vs_null']['runs_z']:.2f})",
            f"- AR(5) residual: **{ext['observed']['ar_residual_order5_norm']:.6f}** "
            f"(z={ext['zscores_vs_null']['ar5_residual']:.2f})",
            f"- BM linear complexity (16b×{stats['solved_count']} keys): "
            f"**{ext['observed']['berlekamp_massey_bits_16_per_key']}** "
            f"(z={ext['zscores_vs_null']['bm_complexity']:.2f})",
            f"- {ext['interpretation']}",
        ]
    lines += ["", f"**Conclusion:** {hyp['conclusion']}"]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="Puzzle constraint graph + research runner")
    ap.add_argument("cmd", choices=["graph", "stats", "stats-extended", "hypotheses", "normalize", "all"])
    ap.add_argument("-o", "--output", help="output path for normalize")
    ap.add_argument("--monte-carlo", type=int, default=200)
    args = ap.parse_args()

    OUT_GRAPH.parent.mkdir(parents=True, exist_ok=True)

    if args.cmd in ("graph", "all"):
        g = build_constraint_graph()
        OUT_GRAPH.write_text(json.dumps(g, indent=2))
        print(f"Wrote {OUT_GRAPH}")

    ext_stats: dict | None = None

    if args.cmd == "normalize":
        out = Path(args.output) if args.output else OUT_NORM
        doc = export_normalized_keys()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(doc, indent=2))
        print(f"Wrote {out} ({doc['count']} keys)")
        print(f"Formula: {doc['definition']['frac_pos']}")
        for row in doc["keys"][:5]:
            print(f"  #{row['puzzle']:3d}  frac={row['frac_pos']:.10f}  k={row['k_hex']}")
        print("  ...")
        for row in doc["keys"][-3:]:
            print(f"  #{row['puzzle']:3d}  frac={row['frac_pos']:.10f}  k={row['k_hex']}")
        return 0

    if args.cmd in ("stats", "all"):
        s = run_stats(args.monte_carlo)
        OUT_STATS.write_text(json.dumps(s, indent=2))
        print(f"Wrote {OUT_STATS}")
        print(s["interpretation"])

    if args.cmd in ("stats-extended", "all"):
        ext_stats = run_stats_extended(args.monte_carlo)
        OUT_EXT.write_text(json.dumps(ext_stats, indent=2))
        print(f"Wrote {OUT_EXT}")
        print(ext_stats["interpretation"])

    if args.cmd in ("hypotheses", "all"):
        h = run_hypotheses()
        OUT_HYP.write_text(json.dumps(h, indent=2))
        print(f"Wrote {OUT_HYP}")

    if args.cmd == "all":
        stats_doc = json.loads(OUT_STATS.read_text())
        if ext_stats is None and OUT_EXT.exists():
            ext_stats = json.loads(OUT_EXT.read_text())
        if ext_stats is not None:
            stats_doc["extended"] = ext_stats
        md = render_md(
            json.loads(OUT_GRAPH.read_text()),
            stats_doc,
            json.loads(OUT_HYP.read_text()),
        )
        OUT_MD.write_text(md)
        print(f"Wrote {OUT_MD}")
        print()
        print(md)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
