"""Bounded seed test of the archived 5-draw, 148-bit Mother key assembly.

Source: eliptic-2.1.0.tgz support.c and krypto_knot.c, using 32-bit C long
semantics and the puzzle's assumed leading-bit mask. This is a source-specific
hypothesis, not evidence the puzzle creator used this package.
"""

import hashlib
import json
from pathlib import Path

from kangaroo_solver.puzzle_db import DEFAULT_CSV, load_puzzles


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output" / "marsaglia_mother_source_seed_check_20261020.json"
SEED_LIMIT = 1 << 16
MASK32 = (1 << 32) - 1
COEFF1 = (1941, 1860, 1812, 1776, 1492, 1215, 1066, 12013)
COEFF2 = (1111, 2222, 3333, 4444, 5555, 6666, 7777, 9272)


def s16(value):
    value &= 0xFFFF
    return value if value < 0x8000 else value - 0x10000


class Mother:
    def __init__(self, seed):
        number = seed & 0x7FFFFFFF
        low = seed & 0xFFFF
        values = []
        for _ in range(18):
            number = 30903 * low + (number >> 16)
            low = number & 0xFFFF
            values.append(s16(low))
        self.m1 = values[:9] + [0]
        self.m2 = values[9:] + [0]
        self.m1[0] = s16(self.m1[0] & 0x7FFF)
        self.m2[0] = s16(self.m2[0] & 0x7FFF)

    def draw(self):
        for state, weights in ((self.m1, COEFF1), (self.m2, COEFF2)):
            state[2:10] = state[1:9]
            total = (state[0] + sum(w * state[i + 2]
                                    for i, w in enumerate(weights))) & MASK32
            state[0] = s16(total >> 16)
            state[1] = s16(total)
        return ((self.m1[1] << 16) + self.m2[1]) & MASK32


def next_source_key(rng):
    words = [rng.draw() for _ in range(5)]
    words[0] &= 0xFFFFF  # UPRMASK for the source's 148-bit field.
    value = 0
    for word in words:
        value = (value << 32) | word
    return value


def main():
    known = {p.number: int(p.private_key, 16) for p in load_puzzles() if p.private_key}
    best = []
    max_prefix = -1
    for seed in range(SEED_LIMIT):
        rng = Mother(seed)
        prefix = 0
        for tier in range(1, 71):
            source_key = next_source_key(rng)
            candidate = (1 << (tier - 1)) | (source_key & ((1 << (tier - 1)) - 1))
            if candidate != known[tier]:
                break
            prefix = tier
        if prefix > max_prefix:
            max_prefix = prefix
            best = [seed]
        elif prefix == max_prefix:
            best.append(seed)
    result = {
        "seed_range": [0, SEED_LIMIT - 1],
        "seed_count": SEED_LIMIT,
        "source_layout": "five 32-bit Mother draws in source BIGINT order, top word masked to 20 bits",
        "puzzle_mask": "2^(tier-1) OR lower (tier-1) bits of source key",
        "max_exact_prefix_through_tier_70": max_prefix,
        "best_seed_count": len(best),
        "best_seed_examples": best[:20],
        "input_sha256": hashlib.sha256(DEFAULT_CSV.read_bytes()).hexdigest(),
        "limit": "Only 2^16 of 2^32 possible source seeds, one index origin, 32-bit unsigned-long semantics and one mask are tested.",
    }
    OUT.write_text(json.dumps(result, indent=2) + "\n")
    print("seeds", SEED_LIMIT, "best prefix", max_prefix, "best seeds", len(best), "output", OUT)


if __name__ == "__main__":
    main()
