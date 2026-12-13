"""Finite, reproducible #140 candidate batch from two archived R2 estimates.

Run: python3 -m research.analysis.puzzle140_r2_template_batch_20261020
This is candidate verification, not evidence that these templates predict keys.
"""

import hashlib
import json
from fractions import Fraction
from pathlib import Path

from kangaroo_solver.ctheory import decompose_level1, decompose_level2
from kangaroo_solver.puzzle_db import DEFAULT_CSV, load_puzzles
from research.analysis.generator_all_unknown_targets_20261020 import compressed


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output" / "puzzle140_r2_template_batch_20261020.json"
OUT_EXTENDED = ROOT / "output" / "puzzle140_r2_template_batch_extended_20261020.json"


def r2(key):
    return decompose_level2(decompose_level1(key)[0])[0]


def main(extended=False):
    puzzles = {p.number: p for p in load_puzzles()}
    target = puzzles[140]
    assert target.public_key
    solved = [p for n, p in puzzles.items() if n in range(105, 136, 5)]
    assert len(solved) == 7 and all(p.private_key for p in solved)

    templates = [("start", Fraction(0)), ("midpoint", Fraction(1, 2)),
                 ("end", Fraction(1))]
    for p in solved:
        key = int(p.private_key, 16)
        root = r2(key)
        low, high = root**9, (root + 1)**9 - 1
        templates.append((f"solved_{p.number}_fiber_fraction",
                          Fraction(key - low, high - low)))
    initial_fractions = {fraction for _, fraction in templates}
    if extended:
        templates.extend((f"grid_{j}_of_16", Fraction(j, 16)) for j in range(1, 16))

    estimates = [("forward_fused", 47286),
                 ("gap_five", round(1037290849 / 21782))]
    tested = {}
    radius = 96 if extended else 12
    for label, center in estimates:
        for root in range(center - radius, center + radius + 1):
            low, high = root**9, (root + 1)**9 - 1
            for template, fraction in templates:
                if extended and abs(root - center) <= 12 and fraction in initial_fractions:
                    continue  # Checked in the first 500-candidate batch.
                key = low + ((high - low) * fraction.numerator // fraction.denominator)
                if not target.range_min <= key <= target.range_max:
                    continue
                tested.setdefault(key, []).append((label, root, template))

    matches = []
    for key, origins in tested.items():
        if compressed(key).hex() == target.public_key.lower():
            matches.append({"key_hex": hex(key), "origins": origins})

    payload = {
        "target": 140,
        "target_public_key": target.public_key,
        "estimates": estimates,
        "root_radius": radius,
        "template_names": [name for name, _ in templates],
        "candidate_count": len(tested),
        "matches": matches,
        "first_candidates": [hex(k) for k in list(tested)[:10]],
        "input_sha256": hashlib.sha256(DEFAULT_CSV.read_bytes()).hexdigest(),
        "scope": "Extended batch excludes the original 500 candidates; no validated probability gain over uniform search." if extended else "Two R2 estimates times 25 roots times 10 within-fiber positions; no validated probability gain over uniform search.",
    }
    output = OUT_EXTENDED if extended else OUT
    output.write_text(json.dumps(payload, indent=2) + "\n")
    print("candidates", len(tested), "matches", len(matches), "output", output)


if __name__ == "__main__":
    import sys
    main(extended="--extended" in sys.argv[1:])
