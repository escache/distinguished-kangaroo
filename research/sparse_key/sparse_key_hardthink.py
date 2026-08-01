#!/usr/bin/env python3
"""Assertions for the hard-think note: Rule A vs Rule B divergence."""

from __future__ import annotations

import json
from pathlib import Path

from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.secp256k1 import compress_pubkey, scalar_mul

ORIG = int("1000000000000000000000000000000380000000000000000000000000000031", 16)
MID, TAIL = 0x38, 0x31


def frame(t: int) -> int:
    return (1 << (252 - t)) ^ (MID << (124 - t))


def rule_a(t: int) -> int:
    """Fixed-tail co-shift."""
    return (1 << (252 - t)) + (MID << (124 - t)) + TAIL


def rule_b(prev: int, t: int) -> int:
    """Nested prev via XOR frame."""
    return frame(t) ^ prev


def main() -> int:
    solved = {p.number: int(p.private_key, 16) for p in load_puzzles() if p.private_key}

    assert rule_a(0) == ORIG
    assert ORIG ^ frame(0) == TAIL == solved[6]
    assert rule_b(TAIL, 0) == ORIG

    a_m1 = rule_a(-1)
    b_m1 = rule_b(ORIG, -1)
    assert a_m1 != b_m1
    assert a_m1 == int("2000000000000000000000000000000700000000000000000000000000000031", 16)
    assert b_m1 == int("3000000000000000000000000000000480000000000000000000000000000031", 16)

    # known keys look unstructured vs msb+prev
    pairs = [(n, solved[n - 1], solved[n]) for n in sorted(solved) if n - 1 in solved]
    exact = sum(1 for n, prev, act in pairs if ((1 << (n - 1)) + prev) == act)
    assert exact == 2  # only #2,#3

    report = {
        "rule_A_k0": f"{rule_a(0):064x}",
        "rule_A_km1": f"{a_m1:064x}",
        "rule_B_km1_prev_ORIG": f"{b_m1:064x}",
        "A_equals_B_at_km1": False,
        "peel_ORIG": hex(ORIG ^ frame(0)),
        "btc_msb_plus_prev_exact": exact,
        "btc_pairs": len(pairs),
        "ORIG_pub": compress_pubkey(scalar_mul(ORIG)),
        "note": "See output/sparse_key_hardthink.md",
    }
    Path("output/sparse_key_hardthink.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))
    print("Wrote output/sparse_key_hardthink.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
