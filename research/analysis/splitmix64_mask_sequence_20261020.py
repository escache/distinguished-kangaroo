"""Exact SplitMix64 output-sequence check under a leading-bit mask.

Run: python3 -m research.analysis.splitmix64_mask_sequence_20261020
"""

import hashlib
import json
from pathlib import Path

from kangaroo_solver.puzzle_db import DEFAULT_CSV, load_puzzles


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output" / "splitmix64_mask_sequence_20261020.json"
MASK = (1 << 64) - 1
GAMMA = 0x9E3779B97F4A7C15
M1 = 0xBF58476D1CE4E5B9
M2 = 0x94D049BB133111EB
I1 = pow(M1, -1, 1 << 64)
I2 = pow(M2, -1, 1 << 64)


def unxorshift_right(y, shift):
    x = y
    for _ in range(7):
        x = y ^ (x >> shift)
    return x & MASK


def mix(z):
    z = ((z ^ (z >> 30)) * M1) & MASK
    z = ((z ^ (z >> 27)) * M2) & MASK
    return z ^ (z >> 31)


def unmix(y):
    z = unxorshift_right(y, 31)
    z = (z * I2) & MASK
    z = unxorshift_right(z, 27)
    z = (z * I1) & MASK
    return unxorshift_right(z, 30)


def main():
    known = {p.number: int(p.private_key, 16) for p in load_puzzles() if p.private_key}
    anchor_tier = 65
    anchor_output = known[anchor_tier] & MASK
    state_at_anchor = unmix(anchor_output)
    assert mix(state_at_anchor) == anchor_output
    cases = []
    for stride in (1, 4):
        mismatches = []
        matches = 0
        checked = 0
        for tier, key in sorted(known.items()):
            visible = min(64, tier - 1)
            if visible == 0 or tier == anchor_tier:
                continue
            mask = (1 << visible) - 1
            predicted = mix((state_at_anchor + (tier - anchor_tier) * stride * GAMMA) & MASK)
            checked += 1
            if (predicted & mask) == (key & mask):
                matches += 1
            else:
                mismatches.append({"tier": tier, "visible_bits": visible,
                                   "predicted_low": f"{predicted & mask:x}",
                                   "observed_low": f"{key & mask:x}"})
        cases.append({"output_stride_per_key": stride, "anchor_tier": anchor_tier,
                      "keys_checked": checked, "matches": matches,
                      "first_mismatches": mismatches[:5],
                      "first_fullwidth_holdout": next((x for x in mismatches if x["visible_bits"] == 64), None)})
    payload = {
        "assertion_tested": "A single SplitMix64 stream supplies each puzzle key's low 64 bits directly, with one or four draws per key; tier 65 alone determines the stream state",
        "mask_assumption": "P_N=2^(N-1)+(K_N mod 2^(N-1))",
        "known_key_count": len(known), "anchor_output_hex": f"{anchor_output:016x}",
        "cases": cases,
        "input_sha256": hashlib.sha256(DEFAULT_CSV.read_bytes()).hexdigest(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    OUT.write_text(json.dumps(payload, indent=2) + "\n")
    for case in cases:
        print("stride", case["output_stride_per_key"], "matches", case["matches"],
              "/", case["keys_checked"], "first full-width miss", case["first_fullwidth_holdout"])
    print(OUT)


if __name__ == "__main__":
    main()
