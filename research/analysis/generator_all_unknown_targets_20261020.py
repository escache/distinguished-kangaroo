"""Verify existing generator-model candidates against every unsolved target <=160.

Run: python3 -m research.analysis.generator_all_unknown_targets_20261020
"""

import hashlib
import json
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric import ec

from kangaroo_solver.puzzle_db import DEFAULT_CSV, load_puzzles
from research.analysis.splitmix64_mask_sequence_20261020 import GAMMA, MASK, mix, unmix


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output" / "generator_all_unknown_targets_20261020.json"
MOD = 2147483647


def compressed(k):
    point = ec.derive_private_key(k, ec.SECP256K1()).public_key().public_numbers()
    return bytes([2 + (point.y & 1)]) + point.x.to_bytes(32, "big")


def hash160(pub):
    return hashlib.new("ripemd160", hashlib.sha256(pub).digest()).hexdigest()


def splitmix_candidate(tier, state65, low_pos):
    low_state = (state65 + (tier - 65) * 4 * GAMMA) & MASK
    words = [mix((low_state + (j - low_pos) * GAMMA) & MASK) for j in range(4)]
    source = sum(word << (64 * (3 - j if low_pos == 3 else j))
                 for j, word in enumerate(words))
    return (1 << (tier - 1)) | (source & ((1 << (tier - 1)) - 1))


def lehmer_candidate(tier, anchor31, multiplier, block_words, reverse):
    anchor_pos = block_words * 64 + (block_words - 1 if reverse else 0)
    words = [anchor31 * pow(multiplier, block_words * (tier - 1) + j - anchor_pos, MOD) % MOD
             for j in range(block_words)]
    source = sum(word << (31 * (block_words - 1 - j if reverse else j))
                 for j, word in enumerate(words))
    return (1 << (tier - 1)) | (source & ((1 << (tier - 1)) - 1))


def main():
    puzzles = load_puzzles()
    solved = [p for p in puzzles if p.private_key]
    unknown = [p for p in puzzles if not p.private_key and p.number <= 160]
    assert len(solved) == 83 and len(unknown) == 77

    # Confirm the database hash format with every known private key before
    # using the same verifier for address-only unknown targets.
    known_hash_checks = sum(hash160(compressed(int(p.private_key, 16))) == p.hash160
                            for p in solved)
    assert known_hash_checks == len(solved)

    anchor65 = next(int(p.private_key, 16) for p in solved if p.number == 65)
    state65 = unmix(anchor65 & MASK)
    anchor31 = anchor65 & ((1 << 31) - 1)
    models = [(f"splitmix64_lowword_{pos}",
               lambda tier, pos=pos: splitmix_candidate(tier, state65, pos))
              for pos in (0, 3)]
    models += [(f"lehmer_{multiplier}_{block_words}_{int(reverse)}",
                lambda tier, multiplier=multiplier, block_words=block_words, reverse=reverse:
                lehmer_candidate(tier, anchor31, multiplier, block_words, reverse))
               for multiplier in (16807, 48271)
               for block_words in (8, 9)
               for reverse in (False, True)]

    results = []
    for label, make_key in models:
        matches = []
        for p in unknown:
            k = make_key(p.number)
            assert p.range_min <= k <= p.range_max
            pub = compressed(k)
            if p.public_key:
                matched = pub.hex() == p.public_key.lower()
            else:
                matched = hash160(pub) == p.hash160
            if matched:
                matches.append({"tier": p.number, "private_key_hex": f"{k:x}"})
        results.append({"model": label, "targets_checked": len(unknown), "matches": matches})

    partial_checks = []
    for p in unknown:
        extra_bits = p.number - 1 - 64
        if not (0 <= extra_bits <= 16):
            continue
        low64 = mix((state65 + (p.number - 65) * GAMMA) & MASK)
        hits = []
        for upper in range(1 << extra_bits):
            k = (1 << (p.number - 1)) | (upper << 64) | low64
            if hash160(compressed(k)) == p.hash160:
                hits.append(f"{k:x}")
        partial_checks.append({"tier": p.number, "extra_bits_enumerated": extra_bits,
                               "candidates_checked": 1 << extra_bits, "matching_keys": hits})

    payload = {
        "assertion_tested": "Ten fixed generator/packing models derived from solved #65 checked against every unsolved tier <=160",
        "known_compressed_hash_checks": known_hash_checks,
        "unknown_count": len(unknown), "unknown_tiers": [p.number for p in unknown],
        "model_results": results,
        "one_draw_low64_partial_enumeration": partial_checks,
        "nonclaim": "No result for generator states, seeds, or output mappings outside these ten fixed models",
        "input_sha256": hashlib.sha256(DEFAULT_CSV.read_bytes()).hexdigest(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    OUT.write_text(json.dumps(payload, indent=2) + "\n")
    print("verified known hashes", known_hash_checks)
    print("unknown targets", len(unknown), "models", len(models),
          "candidate checks", len(unknown) * len(models))
    for row in results:
        print(row["model"], "matches", len(row["matches"]))
    print("partial low64 targets", len(partial_checks), "candidate checks",
          sum(x["candidates_checked"] for x in partial_checks), "matches",
          sum(len(x["matching_keys"]) for x in partial_checks))
    print(OUT)


if __name__ == "__main__":
    main()
