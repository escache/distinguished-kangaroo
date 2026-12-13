"""Conditional eight-word-per-wallet-key lagged RNG check.

Run: python3 -m research.analysis.archive_rng_wordstream_check_20261020
"""

import hashlib
import json
from pathlib import Path

from kangaroo_solver.puzzle_db import DEFAULT_CSV, load_puzzles


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output" / "archive_rng_wordstream_check_20261020.json"
KNOWN = {p.number: int(p.private_key, 16) for p in load_puzzles() if p.private_key}


def stream(reverse, word_bits, block_words=None):
    words = {}
    if block_words is None:
        block_words = 256 // word_bits
    for tier, key in KNOWN.items():
        for j in range(block_words):
            bits = min(word_bits, max(0, tier - 1 - word_bits * j))
            if bits == 0:
                continue
            position = block_words * (tier - 1) + (block_words - 1 - j if reverse else j)
            words[position] = ((key >> (word_bits * j)) & ((1 << bits) - 1), bits)
    return words


def check(words, lag1, lag2, op):
    counts = {bits: {"tested": 0, "matched": 0} for bits in (1, 8, 16, 32, 64)}
    failures = {bits: [] for bits in counts}
    for pos in sorted(words):
        if pos - lag1 not in words or pos - lag2 not in words:
            continue
        a, abits = words[pos - lag1]
        b, bbits = words[pos - lag2]
        got, gbits = words[pos]
        available = min(abits, bbits, gbits)
        predicted = (a + b) if op == "add" else (a ^ b)
        for bits, count in counts.items():
            if available < bits:
                continue
            mask = (1 << bits) - 1
            count["tested"] += 1
            if (predicted & mask) == (got & mask):
                count["matched"] += 1
            elif len(failures[bits]) < 3:
                failures[bits].append({"word_position": pos, "observed": f"{got & mask:x}",
                                       "predicted": f"{predicted & mask:x}"})
    return {"lag1": lag1, "lag2": lag2, "operation": op,
            "by_known_low_bits": counts, "first_failures": failures}


def main():
    cases = []
    for word_bits in (16, 32, 64):
      for reverse in (False, True):
        words = stream(reverse, word_bits)
        checks = [check(words, lag1, lag2, "add") for lag1, lag2 in
                  ((55, 24), (55, 31), (73, 31), (73, 42), (87, 13),
                   (87, 74), (97, 33), (97, 64), (98, 27), (98, 71))]
        checks += [check(words, 250, lag2, "xor") for lag2 in (103, 147)]
        cases.append({"word_bits": word_bits,
                      "word_order": "least_significant_first" if not reverse else
                      "most_significant_first", "known_words": len(words),
                      "known_full_words": sum(bits == word_bits for _, bits in words.values()),
                      "checks": checks})
    park_miller = []
    for word_bits, block_words in ((32, 8), (31, 8), (31, 9)):
      for reverse in (False, True):
        words = stream(reverse, word_bits, block_words)
        full = {pos: value for pos, (value, bits) in words.items() if bits == word_bits}
        violations = [pos for pos, value in full.items() if not (0 < value < 2147483647)]
        adjacent = [pos for pos in full if pos - 1 in full]
        recurrence_matches = [pos for pos in adjacent
                              if full[pos] == (16807 * full[pos - 1]) % 2147483647]
        park_miller.append({"word_bits": word_bits, "block_words": block_words,
                            "word_order": "least_significant_first" if not reverse else
                            "most_significant_first", "full_words_checked": len(full),
                            "range_violations": len(violations),
                            "first_range_violations": violations[:5],
                            "adjacent_pairs_checked": len(adjacent),
                            "recurrence_matches": len(recurrence_matches)})
    result = {
        "assertion_tested": "Direct 256-bit wallet key assembly from fixed-width PRNG words; exact puzzle mask preserves low word bits; no skipped PRNG outputs",
        "conventions": "Tier N occupies block_words*(N-1)..block_words*N-1; j-th low word exposes min(word_bits,max(0,N-1-word_bits*j)) low bits; both word orders and widths 16/32/64 tested",
        "cases": cases,
        "park_miller_32bit": park_miller,
        "input_sha256": hashlib.sha256(DEFAULT_CSV.read_bytes()).hexdigest(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    OUT.write_text(json.dumps(result, indent=2) + "\n")
    for case in cases:
        print(case["word_bits"], case["word_order"], "known words", case["known_words"],
              "full", case["known_full_words"])
        for row in case["checks"]:
            print(row["operation"], row["lag1"], row["lag2"],
                  row["by_known_low_bits"][8]["matched"], "/",
                  row["by_known_low_bits"][8]["tested"], "at 8 bits")
    for case in park_miller:
        print("park-miller", case["word_bits"], case["block_words"], case["word_order"], "range violations",
              case["range_violations"], "/", case["full_words_checked"],
              "adjacent recurrence", case["recurrence_matches"], "/",
              case["adjacent_pairs_checked"])
    print(OUT)


if __name__ == "__main__":
    main()
