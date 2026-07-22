#!/usr/bin/env python3
"""
Sparse key program — full chain in REVERSE.

Start from the tip (ORIG, or next-after-ORIG) and walk backwards to the seed.
Each reverse step is the inverse of:

  kill one bit; next bit := prev MSB (=1)   [MSB stream + center stream]

Forward:  key(t+1) = 2·key(t) − 0x31
Reverse:  key(t)   = (key(t+1) + 0x31) / 2

Chain (reverse order):
  nested_next(ORIG) → ORIG = grow(124) → grow(123) → … → grow(0) → peel → key#6=0x31
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.secp256k1 import N as CURVE_N, compress_pubkey, scalar_mul

ORIG_HEX = "1000000000000000000000000000000380000000000000000000000000000031"
ORIG = int(ORIG_HEX, 16)
MID = 0x38
LOW = 0x31  # Bitcoin puzzle #6
GAP = 128
ORIG_T = 124


def grow(t: int) -> int:
    return (1 << (GAP + t)) + MID * (1 << t) + LOW


def forward_step(k: int) -> int:
    """Kill-bit / next:=MSB step with fixed tail (equiv. 2k - 0x31)."""
    return 2 * k - LOW


def reverse_step(k: int) -> int:
    """Inverse: center/MSB slide one bit toward the LSB; bit-length −1."""
    s = k + LOW
    if s & 1:
        raise ValueError(f"reverse_step: {k:#x}+LOW is odd — not on the grow chain")
    return s >> 1


def nested_next(prev: int) -> int:
    msb = prev.bit_length() - 1
    center = msb - GAP
    if center < 0:
        return (1 << (msb + 1)) + prev
    return (1 << (msb + 1)) + MID * (1 << (center + 1)) + prev


def nested_prev(k: int) -> int:
    """Peel MSB + mid block → recover nested tail (previous key)."""
    msb = k.bit_length() - 1
    center = msb - GAP
    if center < 0:
        return k - (1 << msb)
    return k - (1 << msb) - MID * (1 << center)


def bit_positions(n: int) -> list[int]:
    return sorted(i for i in range(n.bit_length() + 1) if (n >> i) & 1)


def describe(k: int, label: str) -> dict:
    return {
        "label": label,
        "key_hex": f"{k:064x}",
        "bit_length": k.bit_length(),
        "popcount": k.bit_count(),
        "msb": k.bit_length() - 1,
        "bit_positions": bit_positions(k),
        "pubkey": compress_pubkey(scalar_mul(k)) if 0 < k < CURVE_N else None,
        "is_orig": k == ORIG,
        "is_seed": k == LOW,
        "valid_scalar": 0 < k < CURVE_N,
    }


def reverse_chain(*, include_nested_tip: bool = True) -> list[dict]:
    """
    Produce the entire chain from tip → seed (REVERSE order).

    Tip options:
      include_nested_tip=True  → start at nested_next(ORIG)  (254-bit)
      include_nested_tip=False → start at ORIG                 (253-bit)
    """
    out: list[dict] = []

    if include_nested_tip:
        tip = nested_next(ORIG)
        out.append(describe(tip, "tip = nested_next(ORIG)  [tail=ORIG]"))
        # First reverse hop: peel nested structure → ORIG
        peeled = nested_prev(tip)
        assert peeled == ORIG
        out.append(describe(peeled, "ORIG = grow(124)  [tail=key#6]"))
        k = peeled
    else:
        out.append(describe(ORIG, "ORIG = grow(124)  [tail=key#6]"))
        k = ORIG

    # Reverse grow steps: ORIG = grow(124) → … → grow(0)
    for t in range(ORIG_T - 1, -1, -1):
        k = reverse_step(k)
        assert k == grow(t), f"t={t}"
        out.append(describe(k, f"grow({t})"))

    # Final peel: grow(0) structure → seed tail key#6
    # grow(0) = 2^128 + 0x38 + 0x31; nested_prev-style on short keys:
    # After reverse_step lands on grow(0), the seed is the fixed LOW tail.
    seed = LOW
    out.append(describe(seed, "seed = Bitcoin key #6 = 0x31"))

    # Verify forward reconstruction
    assert nested_prev(nested_next(ORIG)) == ORIG
    k = grow(0)
    for t in range(0, ORIG_T):
        k = forward_step(k)
        assert k == grow(t + 1)
    assert k == ORIG

    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--from-orig", action="store_true",
                    help="start at ORIG (skip nested tip)")
    ap.add_argument("--head", type=int, default=8, help="print first N reverse steps")
    ap.add_argument("--tail", type=int, default=6, help="print last N reverse steps")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    p6 = get_puzzle(6)
    assert p6 and int(p6.private_key, 16) == LOW

    chain = reverse_chain(include_nested_tip=not args.from_orig)

    report = {
        "process": "reverse_chain",
        "direction": "tip → … → ORIG → … → grow(0) → seed key#6",
        "reverse_step": "key(t) = (key(t+1) + 0x31) / 2",
        "forward_step": "key(t+1) = 2·key(t) − 0x31   [= kill bit; next:=prev MSB]",
        "nested_tip_peel": "nested_prev(tip) = ORIG",
        "seed": {"bitcoin_puzzle": 6, "value": hex(LOW)},
        "length": len(chain),
        "chain": chain,
    }

    out_json = Path("output/sparse_key_reverse_chain.json")
    out_json.write_text(json.dumps(report, indent=2))

    # Compact hex-only list for easy scanning
    hex_lines = [f"{i:4d}  bits={e['bit_length']:3d}  {e['label']:40s}  {e['key_hex']}"
                 for i, e in enumerate(chain)]
    out_txt = Path("output/sparse_key_reverse_chain.txt")
    out_txt.write_text(
        "Sparse key REVERSE chain (tip → seed)\n"
        "reverse_step: key(t) = (key(t+1) + 0x31) / 2\n\n"
        + "\n".join(hex_lines) + "\n"
    )

    md = Path("output/sparse_key_decision.md")
    head = chain[: args.head]
    tail = chain[-args.tail :]
    md.write_text(
        "\n".join(
            [
                "# Sparse key — entire chain in REVERSE",
                "",
                "## Process",
                "",
                "```",
                "tip = nested_next(ORIG)          # 254 bits, tail = ORIG",
                "  ↓  nested_prev (peel)",
                "ORIG = grow(124)                 # 253 bits, tail = key#6",
                "  ↓  reverse_step: (k + 0x31) / 2",
                "grow(123)",
                "  ↓",
                " …",
                "  ↓",
                "grow(0)",
                "  ↓  seed",
                "key#6 = 0x31",
                "```",
                "",
                "Forward inverse of each grow reverse step:",
                "",
                "```",
                "kill one bit; next bit := prev MSB (=1)   # MSB + center streams",
                "≡  key(t+1) = 2·key(t) − 0x31",
                "```",
                "",
                f"## Chain ({len(chain)} entries, reverse order)",
                "",
                "| i | bits | label | key |",
                "|---|------|-------|-----|",
            ]
            + [
                f"| {i} | {e['bit_length']} | {e['label']} | `{e['key_hex'][:16]}…{e['key_hex'][-8:]}` |"
                for i, e in enumerate(head)
            ]
            + ["| … | … | … | … |"]
            + [
                f"| {len(chain) - args.tail + j} | {e['bit_length']} | {e['label']} | `{e['key_hex'][:16]}…{e['key_hex'][-8:]}` |"
                for j, e in enumerate(tail)
            ]
            + [
                "",
                f"Full dump: `{out_txt}` / `{out_json}`",
                "",
            ]
        )
    )

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("Sparse key REVERSE chain")
        print(f"  {len(chain)} entries: tip → ORIG → grow(123)..grow(0) → seed #6")
        print(f"  reverse_step: (k + 0x31) / 2")
        print()
        for i, e in enumerate(head):
            print(f"  [{i:3d}] bits={e['bit_length']:3d}  {e['label']}")
            print(f"        {e['key_hex']}")
        print("  …")
        start = len(chain) - args.tail
        for j, e in enumerate(tail):
            i = start + j
            print(f"  [{i:3d}] bits={e['bit_length']:3d}  {e['label']}")
            print(f"        {e['key_hex']}")
        print(f"\nWrote {out_txt}")
        print(f"Wrote {out_json}")
        print(f"Wrote {md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
