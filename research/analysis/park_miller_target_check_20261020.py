"""Direct identity check for archive Park-Miller packed-word candidates.

Run: python3 -m research.analysis.park_miller_target_check_20261020
"""

import hashlib
import json
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric import ec

from kangaroo_solver.puzzle_db import DEFAULT_CSV, load_puzzles


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output" / "park_miller_target_check_20261020.json"
MOD = 2147483647
MULTIPLIERS = (16807, 48271)


def compressed(k):
    point = ec.derive_private_key(k, ec.SECP256K1()).public_key().public_numbers()
    return bytes([2 + (point.y & 1)]) + point.x.to_bytes(32, "big")


def hash160(payload):
    return hashlib.new("ripemd160", hashlib.sha256(payload).digest()).hexdigest()


def main():
    targets = {p.number: p for p in load_puzzles()}
    anchor_word = int(targets[65].private_key, 16) & ((1 << 31) - 1)
    assert 0 < anchor_word < MOD
    cases = []
    for multiplier in MULTIPLIERS:
     for block_words in (8, 9):
      for reverse in (False, True):
       anchor_pos = block_words * 64 + (block_words - 1 if reverse else 0)
       for tier in (66, 71, 140):
            p = targets[tier]
            words = [anchor_word * pow(multiplier, block_words * (tier - 1) + j - anchor_pos, MOD) % MOD
                     for j in range(block_words)]
            source = sum(word << (31 * (block_words - 1 - j if reverse else j))
                         for j, word in enumerate(words))
            candidate = (1 << (tier - 1)) | (source & ((1 << (tier - 1)) - 1))
            pub = compressed(candidate)
            match = (candidate == int(p.private_key, 16) if tier == 66
                     else hash160(pub) == p.hash160 if tier == 71
                     else pub.hex() == p.public_key.lower())
            cases.append({"multiplier": multiplier, "block_words": block_words,
                          "reverse_word_order": reverse,
                          "tier": tier, "candidate_hex": f"{candidate:x}", "match": match})
    payload = {
        "assertion_tested": "Archived 31-bit Lehmer wordstream multipliers 16807/48271, state fixed by puzzle 65 low 31 bits; direct 8/9-word packing and leading-bit mask checked against #66, #71, #140",
        "cases": cases,
        "input_sha256": hashlib.sha256(DEFAULT_CSV.read_bytes()).hexdigest(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    OUT.write_text(json.dumps(payload, indent=2) + "\n")
    for case in cases:
        print(case["multiplier"], case["block_words"], case["reverse_word_order"],
              case["tier"], case["match"])
    print(OUT)


if __name__ == "__main__":
    main()
