"""Check SplitMix64-derived candidate keys against puzzle target identities.

Run: python3 -m research.analysis.splitmix64_target_check_20261020
"""

import hashlib
import json
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric import ec

from kangaroo_solver.puzzle_db import DEFAULT_CSV, load_puzzles
from research.analysis.splitmix64_mask_sequence_20261020 import GAMMA, MASK, mix, unmix


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output" / "splitmix64_target_check_20261020.json"


def compressed(k):
    point = ec.derive_private_key(k, ec.SECP256K1()).public_key().public_numbers()
    return bytes([2 + (point.y & 1)]) + point.x.to_bytes(32, "big")


def hash160(payload):
    return hashlib.new("ripemd160", hashlib.sha256(payload).digest()).hexdigest()


def main():
    targets = {p.number: p for p in load_puzzles()}
    anchor = int(targets[65].private_key, 16) & MASK
    state = unmix(anchor)
    assert mix(state) == anchor
    target71 = targets[71]
    target140 = targets[140]
    assert target71.hash160 and target140.public_key
    cases = []

    # A one-output-per-key model gives only 64 low bits. Puzzle 71 then has
    # exactly six unrecovered low bits, so all 64 candidates can be tested.
    low64 = mix((state + (71 - 65) * GAMMA) & MASK)
    hits = []
    for upper6 in range(64):
        k = (1 << 70) | (upper6 << 64) | low64
        if hash160(compressed(k)) == target71.hash160:
            hits.append(f"{k:x}")
    cases.append({"model": "one_draw_per_key_low64", "target": 71,
                  "candidates_checked": 64, "matching_keys": hits})

    # Four outputs per key specify a full 256-bit source key. The observed
    # low word at tier 65 may be first or last within its four-output block.
    for low_word_position in (0, 3):
        for tier in (71, 140):
            p = targets[tier]
            low_state = (state + (tier - 65) * 4 * GAMMA) & MASK
            words = [mix((low_state + (j - low_word_position) * GAMMA) & MASK)
                     for j in range(4)]
            source = sum(word << (64 * (3 - j if low_word_position == 3 else j))
                         for j, word in enumerate(words))
            # Reorder by significance. For low_word_position=3, the last
            # generated word is the least significant source word.
            candidate = (1 << (tier - 1)) | (source & ((1 << (tier - 1)) - 1))
            pub = compressed(candidate)
            matched = (hash160(pub) == p.hash160 if tier == 71
                       else pub.hex() == p.public_key.lower())
            cases.append({"model": "four_draws_per_key", "low_word_position": low_word_position,
                          "target": tier, "candidates_checked": 1,
                          "candidate_hex": f"{candidate:x}", "target_match": matched})
    payload = {
        "assertion_tested": "Target identity check for fully specified SplitMix64 candidates derived from tier 65 under the exact low-bit mask",
        "cases": cases,
        "input_sha256": hashlib.sha256(DEFAULT_CSV.read_bytes()).hexdigest(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    OUT.write_text(json.dumps(payload, indent=2) + "\n")
    for case in cases:
        print(case["model"], "target", case["target"], "checked",
              case["candidates_checked"], "match", case.get("target_match", bool(case.get("matching_keys"))))
    print(OUT)


if __name__ == "__main__":
    main()
