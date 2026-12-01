"""Check the archived Marsaglia Mother one-output-per-tier hypothesis.

Source: https://ftp.funet.fi/pub/crypt/cryptography/asymmetric/elliptic/eliptic-2.1.0.tgz
support.c lines 74-127. The lower 16 output bits come from mother2[1].
"""

import hashlib
import json
from pathlib import Path

from kangaroo_solver.puzzle_db import DEFAULT_CSV, load_puzzles


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output" / "marsaglia_mother_direct_check_20261020.json"
COEFFICIENTS = (1111, 2222, 3333, 4444, 5555, 6666, 7777, 9272)
MODULUS = 1 << 16


def signed_short(value):
    return value if value < 0x8000 else value - MODULUS


def main():
    observed = {p.number: int(p.private_key, 16) & 0xFFFF
                for p in load_puzzles() if p.private_key and p.number >= 17}
    rows = []
    for tier in range(25, 71):
        if not all(n in observed for n in range(tier - 8, tier + 1)):
            continue
        weighted_sum = sum(weight * signed_short(observed[tier - lag])
                           for lag, weight in enumerate(COEFFICIENTS, 1))
        inferred_previous_carry = (observed[tier] - weighted_sum) % MODULUS
        rows.append({"tier": tier, "low16": observed[tier],
                     "inferred_previous_carry": inferred_previous_carry,
                     "weighted_sum_signed": weighted_sum})
    # The source stores 16-bit words in signed short and accumulates in unsigned
    # long. Check both 32- and 64-bit unsigned-long arithmetic, retaining only
    # the low 16 bits when the next carry is stored back into short.
    pair_matches = {}
    for bits in (32, 64):
        mask = (1 << bits) - 1
        pair_matches[str(bits)] = sum(
            (((rows[i]["weighted_sum_signed"] +
               signed_short(rows[i]["inferred_previous_carry"])) & mask)
             // MODULUS) & 0xFFFF == rows[i + 1]["inferred_previous_carry"]
            for i in range(len(rows) - 1))
    result = {
        "hypothesis": "One consecutive Mother 32-bit output per puzzle key, with its lower 16 bits preserved in the masked private key",
        "equations": len(rows),
        "consecutive_carry_matches_by_unsigned_long_bits": pair_matches,
        "consecutive_carry_pairs": len(rows) - 1,
        "first_mismatch": next(({"tier": rows[i + 1]["tier"],
                                 "observed_inferred_carry": rows[i + 1]["inferred_previous_carry"]}
                                for i in range(len(rows) - 1)
                                if ((((rows[i]["weighted_sum_signed"] +
                                      signed_short(rows[i]["inferred_previous_carry"])) & 0xFFFFFFFF)
                                     // MODULUS) & 0xFFFF)
                                != rows[i + 1]["inferred_previous_carry"]), None),
        "input_sha256": hashlib.sha256(DEFAULT_CSV.read_bytes()).hexdigest(),
        "limit": "Rejects only this direct one-output-per-tier layout; unknown draw counts, packed words, skipped outputs, and hashing are not tested.",
    }
    OUT.write_text(json.dumps(result, indent=2) + "\n")
    print("equations", len(rows), "carry pairs matched", pair_matches,
          "/", len(rows) - 1, "output", OUT)


if __name__ == "__main__":
    main()
