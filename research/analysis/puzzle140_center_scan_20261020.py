"""Scan bounded scalar neighborhoods around the two archived #140 R2 centers.

Run: python3 -m research.analysis.puzzle140_center_scan_20261020
These centers are heuristics without validated search-prior advantage.
"""

import hashlib
import json
from pathlib import Path

from coincurve import PublicKey

from kangaroo_solver.puzzle_db import DEFAULT_CSV, load_puzzles


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output" / "puzzle140_center_scan_20261020.json"
HALF_WIDTH = 1 << 19
ESTIMATES = (("forward_fused", 47286), ("gap_five", round(1037290849 / 21782)))


def main():
    target = next(p for p in load_puzzles() if p.number == 140)
    target_pubkey = bytes.fromhex(target.public_key)
    ranges = []
    matches = []
    tested = 0
    for label, root in ESTIMATES:
        fiber_low = root**9
        fiber_high = (root + 1)**9 - 1
        center = (fiber_low + fiber_high) // 2
        low = max(target.range_min, center - HALF_WIDTH)
        high = min(target.range_max, center + HALF_WIDTH)
        assert fiber_low <= low <= high <= fiber_high
        assert PublicKey.from_valid_secret(center.to_bytes(32, "big")).format(compressed=True)
        for key in range(low, high + 1):
            pubkey = PublicKey.from_valid_secret(key.to_bytes(32, "big")).format(compressed=True)
            if pubkey == target_pubkey:
                matches.append(hex(key))
        count = high - low + 1
        tested += count
        ranges.append({"model": label, "r2": root, "low_hex": hex(low),
                       "high_hex": hex(high), "count": count})

    payload = {"target": 140, "target_public_key": target.public_key,
               "half_width_each_center": HALF_WIDTH, "ranges": ranges,
               "total_candidate_checks": tested, "matches": matches,
               "input_sha256": hashlib.sha256(DEFAULT_CSV.read_bytes()).hexdigest(),
               "note": "Exact local scans only. No evidence that either center is more likely than a uniform scalar."}
    OUT.write_text(json.dumps(payload, indent=2) + "\n")
    print("candidate checks", tested, "matches", len(matches), "output", OUT)


if __name__ == "__main__":
    main()
