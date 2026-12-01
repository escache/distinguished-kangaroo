"""Exact low-word recurrence checks from the historical crypto archive.

Run: python3 -m research.analysis.archive_rng_recurrence_check_20261020
"""

import hashlib
import json
from pathlib import Path

from kangaroo_solver.puzzle_db import DEFAULT_CSV, load_puzzles


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "output" / "archive_rng_recurrence_check_20261020.json"
KNOWN = {p.number: int(p.private_key, 16) for p in load_puzzles() if p.private_key}


def check(lag1, lag2, op, width):
    mask = (1 << width) - 1
    tested = []
    failures = []
    for index in sorted(KNOWN):
        if index - lag1 not in KNOWN or index - lag2 not in KNOWN:
            continue
        got = KNOWN[index] & mask
        left = KNOWN[index - lag1] & mask
        right = KNOWN[index - lag2] & mask
        pred = ((left + right) if op == "add" else (left ^ right)) & mask
        tested.append(index)
        if got != pred:
            failures.append({"tier": index, "observed": f"{got:x}", "predicted": f"{pred:x}"})
    return {"lag1": lag1, "lag2": lag2, "operation": op, "width": width,
            "equations_tested": len(tested), "tiers_tested": tested,
            "matches": len(tested) - len(failures), "first_failures": failures[:3]}


def main():
    cases = [check(lag1, lag2, "add", width)
             for lag1, lag2 in ((55, 24), (55, 31), (73, 31), (73, 42),
                                (87, 13), (87, 74), (97, 33), (97, 64),
                                (98, 27), (98, 71))
             for width in (8, 16, 32, 64)]
    cases += [check(250, lag2, "xor", 32) for lag2 in (103, 147)]
    payload = {
        "assertion_tested": "If one consecutive wallet key exposes one consecutive RNG word in its low bits, test the archive's lagged-addition and r250 recurrences",
        "conditional_assumptions": ["puzzle tier equals consecutive generator output index",
                                    "original generator output low bits survive the puzzle mask",
                                    "one low word per key, no extra whitening or variable draws"],
        "cases": cases,
        "input_sha256": hashlib.sha256(DEFAULT_CSV.read_bytes()).hexdigest(),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    OUT.write_text(json.dumps(payload, indent=2) + "\n")
    for case in cases:
        print(case["operation"], case["lag1"], case["lag2"], case["width"],
              case["matches"], "/", case["equations_tested"])
    print(OUT)


if __name__ == "__main__":
    main()
