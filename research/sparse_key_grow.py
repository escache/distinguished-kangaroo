#!/usr/bin/env python3
"""
Sparse key chain — reproduce ALL known sparse keys, generate unknowns.

KNOWN keys = the grow/ORIG program sequence (not Bitcoin puzzle CSV keys).
  seed = 0x31  (= Bitcoin #6 by coincidence / shared constant)
  grow(t) = 2^(128+t) + 0x38·2^t + 0x31     t = 0..124
  ORIG = grow(124)

Reproduce (REVERSE from tip):
  tip → ORIG → grow(123) → … → grow(0) → seed
  reverse_step: (k + 0x31) / 2

Generate UNKNOWN (FORWARD after ORIG):
  kill one bit; next bit := prev MSB  — on MSB + center streams
  and/or nested_next: tail = entire previous key

Bitcoin puzzle private keys are a DIFFERENT sequence (only #6 matches seed).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kangaroo_solver.secp256k1 import N as CURVE_N, compress_pubkey, scalar_mul

ORIG_HEX = "1000000000000000000000000000000380000000000000000000000000000031"
ORIG = int(ORIG_HEX, 16)
MID, LOW, GAP = 0x38, 0x31, 128
ORIG_T = 124


def grow(t: int) -> int:
    return (1 << (GAP + t)) + MID * (1 << t) + LOW


def reverse_step(k: int) -> int:
    s = k + LOW
    if s & 1:
        raise ValueError(f"not on chain: {k:#x}")
    return s >> 1


def forward_step(k: int) -> int:
    """kill MSB + mid_lo; next bits := prev MSB (=1); tail stays 0x31."""
    return 2 * k - LOW


def kill_and_next_msb(prev: int) -> int:
    msb = prev.bit_length() - 1
    center = msb - GAP
    x = prev
    x ^= 1 << msb
    x |= 1 << (msb + 1)
    if center >= 0:
        mid_lo, mid_hi = center + 3, center + 5
        if (x >> mid_lo) & 1:
            x ^= 1 << mid_lo
        x |= 1 << (mid_hi + 1)
    return x


def nested_next(prev: int) -> int:
    """Unknown after ORIG: center/MSB slide left; tail = full previous key."""
    msb = prev.bit_length() - 1
    center = msb - GAP
    if center < 0:
        return (1 << (msb + 1)) + prev
    return (1 << (msb + 1)) + MID * (1 << (center + 1)) + prev


def nested_prev(k: int) -> int:
    msb = k.bit_length() - 1
    center = msb - GAP
    if center < 0:
        return k - (1 << msb)
    return k - (1 << msb) - MID * (1 << center)


def describe(k: int, label: str, **extra) -> dict:
    d = {
        "label": label,
        "key_hex": f"{k:064x}",
        "bit_length": k.bit_length(),
        "popcount": k.bit_count(),
        "pubkey": compress_pubkey(scalar_mul(k)) if 0 < k < CURVE_N else None,
        "valid_scalar": 0 < k < CURVE_N,
        "is_orig": k == ORIG,
        "is_seed": k == LOW,
    }
    d.update(extra)
    return d


def reproduce_known_reverse() -> list[dict]:
    """Reproduce every known sparse key by walking REVERSE from tip."""
    out: list[dict] = []
    tip = nested_next(ORIG)
    out.append(describe(tip, "UNKNOWN tip = nested_next(ORIG)", status="generated_unknown"))
    assert nested_prev(tip) == ORIG

    k = ORIG
    out.append(describe(k, "KNOWN ORIG = grow(124)", status="known", t=124))
    for t in range(ORIG_T - 1, -1, -1):
        k = reverse_step(k)
        assert k == grow(t)
        # verify forward bit-op roundtrip for t>=3
        if t >= 3:
            assert kill_and_next_msb(k) == grow(t + 1)
        out.append(describe(k, f"KNOWN grow({t})", status="known", t=t))

    out.append(describe(LOW, "KNOWN seed = 0x31 (= BTC #6 constant)", status="known_seed"))
    return out


def generate_unknowns(steps: int = 5) -> list[dict]:
    """Generate unknown keys FORWARD from ORIG."""
    out = []
    # Path A: fixed-tail grow beyond ORIG (t=125..) until 256 bits
    k = ORIG
    for i in range(1, steps + 1):
        t = ORIG_T + i
        if GAP + t >= 256:
            break
        k = forward_step(k)
        assert k == grow(t)
        out.append(describe(k, f"UNKNOWN grow({t}) fixed-tail", status="unknown", t=t, path="fixed_tail"))

    # Path B: nested tail (previous full key) — primary unknown after ORIG
    k = ORIG
    for i in range(1, steps + 1):
        k = nested_next(k)
        if k.bit_length() > 256 or k >= CURVE_N:
            out.append(describe(k, f"UNKNOWN nested +{i} (overflow/unusable)", status="unknown_overflow", path="nested"))
            break
        out.append(describe(k, f"UNKNOWN nested +{i} (tail=previous key)", status="unknown", path="nested"))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--unknown-steps", type=int, default=5)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    assert grow(ORIG_T) == ORIG
    assert nested_prev(ORIG) == LOW

    known_rev = reproduce_known_reverse()
    unknowns = generate_unknowns(args.unknown_steps)

    # known only (exclude tip from known list)
    known_only = [e for e in known_rev if e["status"] in ("known", "known_seed")]

    report = {
        "clarification": (
            "KNOWN keys = sparse grow/ORIG chain (125+seed). "
            "NOT the 82 Bitcoin puzzle CSV keys (only seed 0x31 equals BTC #6)."
        ),
        "method": {
            "reproduce_known": "reverse from tip/ORIG via (k+0x31)/2",
            "generate_unknown_fixed": "forward 2k-0x31 / kill-bit MSB promote",
            "generate_unknown_nested": "nested_next: tail = full previous key",
        },
        "known_count": len(known_only),
        "known_keys_reverse": known_only,
        "unknown_keys": unknowns,
        "primary_next_unknown": unknowns[len([u for u in unknowns if u.get("path")=="fixed_tail"])]
        if any(u.get("path") == "nested" for u in unknowns)
        else unknowns[0],
    }
    # primary = first nested unknown
    nested_unknowns = [u for u in unknowns if u.get("path") == "nested" and u["status"] == "unknown"]
    report["primary_next_unknown"] = nested_unknowns[0] if nested_unknowns else unknowns[0]

    out_json = Path("output/sparse_key_generated.json")
    out_json.write_text(json.dumps(report, indent=2))

    lines = [
        "SPARSE KEY CHAIN — reproduce known + generate unknown",
        "",
        "NOTE: 'known' = grow/ORIG sparse sequence. BTC puzzles are separate (seed=#6 only).",
        "",
        f"=== KNOWN ({len(known_only)}) reproduced in REVERSE ===",
    ]
    for e in known_only[:6]:
        lines.append(f"  {e['label']:40s} bits={e['bit_length']:3d}  {e['key_hex']}")
    lines.append(f"  ... {len(known_only)-12} more ...")
    for e in known_only[-6:]:
        lines.append(f"  {e['label']:40s} bits={e['bit_length']:3d}  {e['key_hex']}")

    lines += ["", f"=== UNKNOWN generated FORWARD ({len(unknowns)}) ==="]
    for e in unknowns:
        lines.append(f"  {e['label']:40s} bits={e['bit_length']:3d}  {e['key_hex']}")
        if e["pubkey"]:
            lines.append(f"    pub={e['pubkey']}")

    prim = report["primary_next_unknown"]
    lines += [
        "",
        "=== PRIMARY NEXT UNKNOWN (nested, tail=ORIG) ===",
        f"  {prim['key_hex']}",
        f"  bits={prim['bit_length']} pop={prim['popcount']}",
        f"  pub={prim['pubkey']}",
    ]
    Path("output/sparse_key_generated.txt").write_text("\n".join(lines) + "\n")

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("Sparse chain: reproduce KNOWN + generate UNKNOWN")
        print()
        print(f"  Reproduced {len(known_only)} known sparse keys (reverse from ORIG/tip)")
        print(f"  Generated  {len(unknowns)} unknown keys forward")
        print()
        print("  PRIMARY NEXT UNKNOWN (nested; tail = previous key = ORIG):")
        print(f"    {prim['key_hex']}")
        print(f"    bits={prim['bit_length']}  pub={prim['pubkey']}")
        print()
        print("  (BTC puzzle keys ≠ this chain, except seed 0x31 = puzzle #6)")
        print(f"\nWrote {out_json}")
        print("Wrote output/sparse_key_generated.txt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
