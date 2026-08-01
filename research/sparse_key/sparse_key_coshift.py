#!/usr/bin/env python3
"""
Co-shift family with fixed low tail 0x31 (the diagram family).

  key(t) = 2^(252-t) + 0x38·2^(124-t) + 0x31

  t=0  → ORIG
  t>0  → MSB+mid shift right (bits shrink)
  t<0  → MSB+mid shift left  (bits grow)

This is NOT the nested-previous-key rule:
  nested(ORIG) = 2^253 + 0x38·2^125 + ORIG
  co_shift(-1) = 2^253 + 0x38·2^125 + 0x31
  nested - co_shift(-1) = ORIG - 0x31
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.secp256k1 import N as CURVE_N, compress_pubkey, scalar_mul

ORIG = int("1000000000000000000000000000000380000000000000000000000000000031", 16)
MID = 0x38
TAIL = 0x31
MSB0 = 252
CENTER0 = 124


def co_shift(t: int) -> int:
    msb = MSB0 - t
    center = CENTER0 - t
    if msb < 0 or center < 0:
        raise ValueError(f"t={t}: msb/center negative")
    return (1 << msb) + (MID << center) + TAIL


def nested_after_orig() -> int:
    return (1 << 253) + (MID << 125) + ORIG


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--t-min", type=int, default=-4)
    ap.add_argument("--t-max", type=int, default=8)
    args = ap.parse_args()

    by_key = {int(p.private_key, 16): p.number for p in load_puzzles() if p.private_key}
    assert co_shift(0) == ORIG

    rows = []
    for t in range(args.t_min, args.t_max + 1):
        try:
            k = co_shift(t)
        except ValueError as exc:
            rows.append({"t": t, "error": str(exc)})
            continue
        pub = compress_pubkey(scalar_mul(k)) if 0 < k < CURVE_N else None
        rows.append({
            "t": t,
            "key_hex": f"{k:064x}",
            "bit_length": k.bit_length(),
            "popcount": k.bit_count(),
            "msb": MSB0 - t,
            "center": CENTER0 - t,
            "mid_hex": hex(MID << (CENTER0 - t)),
            "tail": hex(TAIL),
            "pubkey": pub,
            "is_ORIG": k == ORIG,
            "puzzle_match": by_key.get(k),
            "valid_scalar": 0 < k < CURVE_N,
        })

    k_m1 = co_shift(-1)
    nested = nested_after_orig()

    report = {
        "formula": "key(t)=2^(252-t)+0x38*2^(124-t)+0x31",
        "k_minus_1": {
            "t": -1,
            "closed_form": "2^253 + 0x38*2^125 + 0x31",
            "key_hex": f"{k_m1:064x}",
            "pubkey": compress_pubkey(scalar_mul(k_m1)),
            "note": "left co-shift of ORIG; tail stays 0x31",
        },
        "vs_nested_previous": {
            "nested_after_ORIG": f"{nested:064x}",
            "nested_pubkey": compress_pubkey(scalar_mul(nested)),
            "same_as_k_minus_1": nested == k_m1,
            "difference_hex": f"{(nested - k_m1):x}",
            "difference_meaning": "ORIG - 0x31  (the high sparse body without the tail)",
        },
        "family": rows,
    }

    out_j = Path("output/sparse_key_coshift.json")
    out_t = Path("output/sparse_key_coshift.txt")
    out_j.write_text(json.dumps(report, indent=2))

    lines = [
        "CO-SHIFT family (fixed tail 0x31)",
        "key(t) = 2^(252-t) + 0x38·2^(124-t) + 0x31",
        "",
        "t=-1 (left of ORIG):",
        f"  {k_m1:064x}",
        f"  pub={compress_pubkey(scalar_mul(k_m1))}",
        "  = 2^253 + 0x38·2^125 + 0x31",
        "",
        "NOT the same as nested previous-key step:",
        f"  nested(ORIG) = {nested:064x}",
        f"  difference   = {(nested - k_m1):x}  (= ORIG - 0x31)",
        "",
        f"{'t':>4}  {'bits':>4}  key",
    ]
    for r in rows:
        if "error" in r:
            lines.append(f"{r['t']:>4}  ERROR {r['error']}")
            continue
        mark = "  ← ORIG" if r["is_ORIG"] else ""
        hit = f"  BTC#{r['puzzle_match']}" if r["puzzle_match"] else ""
        lines.append(f"{r['t']:>4}  {r['bit_length']:>4}  {r['key_hex']}{mark}{hit}")

    out_t.write_text("\n".join(lines) + "\n")
    print(out_t.read_text())
    print(f"Wrote {out_j}")
    print(f"Wrote {out_t}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
