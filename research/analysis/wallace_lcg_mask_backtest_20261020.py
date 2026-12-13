"""Backtest archived 15-bit LCG output packing with all possible states.

Run: python3 -m research.analysis.wallace_lcg_mask_backtest_20261020
"""

import hashlib
import json
from pathlib import Path

from kangaroo_solver.puzzle_db import DEFAULT_CSV, load_puzzles


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output" / "wallace_lcg_mask_backtest_20261020.json"
MOD = 1 << 32
A = 1103515245
C = 12345


def advance(state, steps):
    """Advance LCG via affine composition, avoiding sequential search steps."""
    mul, inc = 1, 0
    step_mul, step_inc = A, C
    while steps:
        if steps & 1:
            mul, inc = (step_mul * mul) % MOD, (step_mul * inc + step_inc) % MOD
        step_mul, step_inc = (step_mul * step_mul) % MOD, (step_mul * step_inc + step_inc) % MOD
        steps >>= 1
    return (mul * state + inc) % MOD


def output(state):
    return (state >> 16) & 0x7fff


def main():
    known = {p.number: int(p.private_key, 16) for p in load_puzzles() if p.private_key}
    anchor = known[65] & 0x7fff
    assert all(n in known for n in range(65, 71))
    cases = []
    direct_word = []
    for stride in (1, 8):
        state = known[65] & 0xffffffff
        prediction = advance(state, stride)
        direct_word.append({"draws_per_key": stride, "predicted_66_low32": f"{prediction:08x}",
                            "observed_66_low32": f"{known[66] & 0xffffffff:08x}",
                            "match": prediction == (known[66] & 0xffffffff)})
    for draws_per_key in (17, 18):
        # Every state yielding the observed 15-bit #65 low chunk is covered:
        # lower 16 bits arbitrary and top bit arbitrary.
        survivors = [(top << 31) | (anchor << 16) | low
                     for top in (0, 1) for low in range(1 << 16)]
        counts = {65: len(survivors)}
        for tier in range(66, 71):
            expected = known[tier] & 0x7fff
            survivors = [state for state in survivors
                         if output(advance(state, (tier - 65) * draws_per_key)) == expected]
            counts[tier] = len(survivors)
            if not survivors:
                break
        cases.append({"draws_per_key": draws_per_key,
                      "low_word_position": "first_or_last_same_stride",
                      "candidate_states_after_each_tier": counts,
                      "survivors": len(survivors)})
    result = {
        "assertion_tested": "Archived 32-bit LCG output (state>>16)&0x7fff packed as 17 or 18 consecutive 15-bit words per key; all 2^17 states compatible with #65 low 15 bits tested",
        "mask_assumption": "P_N=2^(N-1)+(K_N mod 2^(N-1))",
        "cases": cases,
        "direct_32bit_output_cases": direct_word,
        "input_sha256": hashlib.sha256(DEFAULT_CSV.read_bytes()).hexdigest(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    OUT.write_text(json.dumps(result, indent=2) + "\n")
    for case in cases:
        print(case["draws_per_key"], case["candidate_states_after_each_tier"])
    for case in direct_word:
        print("direct32", case["draws_per_key"], case["match"])
    print(OUT)


if __name__ == "__main__":
    main()
