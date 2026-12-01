"""Test two consecutive Mother outputs packed into each puzzle key's low 64 bits."""

import hashlib
import json
from pathlib import Path

from kangaroo_solver.puzzle_db import DEFAULT_CSV, load_puzzles
from research.analysis.marsaglia_mother_direct_check_20261020 import (
    COEFFICIENTS, MODULUS, signed_short,
)


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output" / "marsaglia_mother_two_draw_check_20261020.json"


def analyze(words):
    equations = []
    for index in range(8, len(words)):
        weighted_sum = sum(weight * signed_short(words[index - lag])
                           for lag, weight in enumerate(COEFFICIENTS, 1))
        carry = (words[index] - weighted_sum) % MODULUS
        equations.append((index, carry, weighted_sum))
    matches = {}
    for bits in (32, 64):
        mask = (1 << bits) - 1
        matches[str(bits)] = sum(
            (((weighted_sum + signed_short(carry)) & mask) // MODULUS) & 0xFFFF
            == equations[i + 1][1]
            for i, (_, carry, weighted_sum) in enumerate(equations[:-1]))
    return {"equations": len(equations), "carry_pairs": len(equations) - 1,
            "carry_matches_by_unsigned_long_bits": matches}


def main():
    known = {p.number: int(p.private_key, 16) for p in load_puzzles() if p.private_key}
    assert all(tier in known for tier in range(49, 71))
    low_first = []
    high_first = []
    for tier in range(49, 71):
        key = known[tier]
        low_word_low16 = key & 0xFFFF
        high_word_low16 = (key >> 32) & 0xFFFF
        low_first.extend((low_word_low16, high_word_low16))
        high_first.extend((high_word_low16, low_word_low16))
    result = {
        "hypothesis": "Two consecutive 32-bit Mother outputs packed directly into each puzzle key's low 64 bits, with no skipped draws",
        "tiers": [49, 70],
        "output_words_per_order": len(low_first),
        "low_word_first": analyze(low_first),
        "high_word_first": analyze(high_first),
        "input_sha256": hashlib.sha256(DEFAULT_CSV.read_bytes()).hexdigest(),
        "limit": "Does not test three or more draws per key, hashing, skipping, or a different mask.",
    }
    OUT.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
