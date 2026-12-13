"""Exact binary linear-complexity check for consecutive puzzle low bits.

Run: python3 -m research.analysis.lowbit_linear_state_20261019
"""

import json
import random
from pathlib import Path

from kangaroo_solver.puzzle_db import load_puzzles


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output" / "lowbit_linear_state_20261019.json"
SEED = 20261019
REPS = 2000


def berlekamp_massey(bits):
    nbits = len(bits)
    connection = [1] + [0] * nbits
    old = connection.copy()
    degree = 0
    last = -1
    for n in range(nbits):
        discrepancy = bits[n]
        for j in range(1, degree + 1):
            discrepancy ^= connection[j] & bits[n - j]
        if discrepancy:
            prior = connection.copy()
            shift = n - last
            for j in range(nbits + 1 - shift):
                connection[j + shift] ^= old[j]
            if 2 * degree <= n:
                degree = n + 1 - degree
                old = prior
                last = n
    return degree


def fixed_order_feasibility(bits, order):
    """Independent GF(2) Gaussian elimination of order-`order` equations."""
    pivots = {}
    for t in range(order, len(bits)):
        row = sum(bits[t - j] << (j - 1) for j in range(1, order + 1))
        rhs = bits[t]
        while row:
            pivot = row.bit_length() - 1
            if pivot not in pivots:
                pivots[pivot] = (row, rhs)
                break
            old_row, old_rhs = pivots[pivot]
            row ^= old_row
            rhs ^= old_rhs
        else:
            if rhs:
                return False, t, len(pivots)
    return True, None, len(pivots)


def main():
    keys = {p.number: int(p.private_key, 16) for p in load_puzzles() if p.private_key}
    assert all(n in keys for n in range(2, 71))
    bits = [keys[n] & 1 for n in range(2, 71)]
    degree = berlekamp_massey(bits)
    feasible, contradiction, rank = fixed_order_feasibility(bits, 32)
    assert degree == 33
    assert not feasible and contradiction == 64
    rng = random.Random(SEED)
    control_degrees = [berlekamp_massey([rng.getrandbits(1) for _ in bits]) for _ in range(REPS)]
    result = {
        "tiers": [2, 70], "bit_count": len(bits), "bits": "".join(map(str, bits)),
        "berlekamp_massey_degree": degree,
        "fixed_order_32_feasible": feasible,
        "first_order_32_contradiction_tier": contradiction + 2,
        "rank_before_contradiction": rank,
        "control_seed": SEED, "control_repetitions": REPS,
        "control_mean_degree": sum(control_degrees) / REPS,
        "control_fraction_degree_at_least_observed": sum(x >= degree for x in control_degrees) / REPS,
        "interpretation": "Excludes consecutive <=32-bit GF(2)-linear state with linear output bit, conditional on puzzle low bits being direct outputs; does not exclude nonlinear or wider generators.",
    }
    OUT.write_text(json.dumps(result, indent=2) + "\n")
    print("low-bit linear complexity", degree, "over", len(bits), "bits")
    print("order-32 contradiction at puzzle", contradiction + 2, "rank", rank)
    print("random-control mean", round(result["control_mean_degree"], 3),
          "fraction >= observed", round(result["control_fraction_degree_at_least_observed"], 3))
    print(OUT)


if __name__ == "__main__":
    main()
