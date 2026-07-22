#!/usr/bin/env python3
"""
Sparse key program — bit operation derived backwards.

Per stream (MSB stream + center/mid stream):
  1. KILL one bit (the trailing bit of that stream)
  2. The NEXT bit becomes the first MSB of the previous key (= 1)

For grow keys with clean mid/MSB separation (t >= 3):

  msb    = bit_length(prev) - 1
  center = msb - 128           # low bit of 0x38 block is at center
  mid_lo = center + 3          # 0x38 = bits {3,4,5} relative
  mid_hi = center + 5

  kill  msb,      set msb+1     := 1   # next bit ← prev MSB
  kill  mid_lo,   set mid_hi+1 := 1   # next bit ← prev MSB (same value)

Tail 0x31 (= Bitcoin key #6) is kept. Bit-length grows by +1.

ORIG peels to key#6. After ORIG, nest the full previous key as tail.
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


def bit_positions(n: int) -> list[int]:
    return sorted(i for i in range(n.bit_length() + 1) if (n >> i) & 1)


def grow(t: int) -> int:
    return (1 << (GAP + t)) + MID * (1 << t) + LOW


def kill_and_next_msb(prev: int) -> int:
    """
    Canonical bit step (forward):

      kill one bit → next bit := first MSB of prev (= 1)

    Applied to both the MSB stream and the center (0x38) stream.
    """
    msb = prev.bit_length() - 1
    center = msb - GAP
    x = prev

    # MSB stream: kill old MSB; next bit becomes prev's MSB (1)
    x ^= 1 << msb
    x |= 1 << (msb + 1)

    # Center stream: kill lowest mid bit; next bit above mid block := 1
    if center >= 0:
        mid_lo = center + 3  # bit 3 of 0x38
        mid_hi = center + 5  # bit 5 of 0x38
        if (x >> mid_lo) & 1:
            x ^= 1 << mid_lo
        x |= 1 << (mid_hi + 1)

    return x


def nested_next(prev: int) -> int:
    """After ORIG: same left-slide, but tail = entire previous key."""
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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    # Verify kill/promote matches grow for t=3..123
    for t in range(3, ORIG_T):
        assert kill_and_next_msb(grow(t)) == grow(t + 1), t
    assert grow(ORIG_T) == ORIG
    assert nested_prev(ORIG) == LOW
    p6 = get_puzzle(6)
    assert p6 and int(p6.private_key, 16) == LOW

    # Demo around t=70
    g69, g70, g71 = grow(69), grow(70), grow(71)
    assert kill_and_next_msb(g69) == g70
    assert kill_and_next_msb(g70) == g71

    nxt = nested_next(ORIG)

    def describe_step(prev: int, nxt_k: int) -> dict:
        pb, nb = set(bit_positions(prev)), set(bit_positions(nxt_k))
        return {
            "prev_bits": sorted(pb),
            "next_bits": sorted(nb),
            "killed": sorted(pb - nb),
            "born": sorted(nb - pb),
            "prev_msb": prev.bit_length() - 1,
            "next_msb": nxt_k.bit_length() - 1,
        }

    step70 = describe_step(g70, kill_and_next_msb(g70))

    report = {
        "decision": "kill_one_bit_next_becomes_prev_msb",
        "bit_operation": {
            "rule": "kill one bit; the next bit := first MSB of prev key (=1)",
            "streams": ["MSB stream", "center 0x38 stream"],
            "detail": {
                "msb": "kill msb; set msb+1 := 1",
                "center": "kill mid_lo (center+3); set mid_hi+1 (center+6) := 1",
                "tail": "0x31 = Bitcoin key #6 kept until ORIG",
            },
        },
        "example_t70": {
            "prev": f"{g70:064x}",
            "next": f"{kill_and_next_msb(g70):064x}",
            "transition": step70,
            "explanation": (
                f"kill MSB {step70['killed'][1]} → set next bit {step70['born'][1]} := prev MSB; "
                f"kill mid {step70['killed'][0]} → set next bit {step70['born'][0]} := prev MSB"
            ),
        },
        "ORIG": {
            "peels_to": "0x31 = Bitcoin key #6",
            "key_hex": ORIG_HEX,
            "pubkey": compress_pubkey(scalar_mul(ORIG)),
        },
        "next_after_ORIG": {
            "key_hex": f"{nxt:064x}",
            "bit_length": nxt.bit_length(),
            "popcount": nxt.bit_count(),
            "pubkey": compress_pubkey(scalar_mul(nxt)),
            "tail": "entire ORIG",
            "valid_scalar": 0 < nxt < CURVE_N,
        },
    }

    Path("output/sparse_key_decision.json").write_text(json.dumps(report, indent=2))

    md = "\n".join(
        [
            "# Sparse key — kill one bit, next bit := prev MSB",
            "",
            "## Bit operation",
            "",
            "```",
            "kill one bit",
            "the NEXT bit := first MSB of previous key  (always 1)",
            "```",
            "",
            "Applied to two streams in parallel:",
            "",
            "| stream | kill | next bit becomes prev MSB |",
            "|--------|------|---------------------------|",
            "| MSB    | `msb` | `msb+1 := 1` |",
            "| center (`0x38`) | `mid_lo = center+3` | `mid_hi+1 := 1` |",
            "",
            "Tail `0x31` (= Bitcoin key **#6**) stays put. Bit-length **+1**.",
            "",
            "## Example at t=70",
            "",
            f"```",
            f"prev bits: {step70['prev_bits']}",
            f"kill:      {step70['killed']}",
            f"born:      {step70['born']}   # each is 'next bit' after a kill, value = prev MSB",
            f"next bits: {step70['next_bits']}",
            f"```",
            "",
            "## ORIG / next",
            "",
            "```",
            "ORIG = 2^252 + 0x38·2^124 + key#6",
            "```",
            "",
            "After ORIG, nest full previous key as tail:",
            "",
            f"- next: `{nxt:064x}`",
            f"- pubkey: `{compress_pubkey(scalar_mul(nxt))}`",
            "",
        ]
    )
    Path("output/sparse_key_decision.md").write_text(md)

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("Sparse key — kill one bit; next bit := prev MSB")
        print()
        print("  MSB stream:    kill msb      →  msb+1    := 1")
        print("  center stream: kill mid_lo   →  mid_hi+1 := 1")
        print("  (1 = first MSB of previous key)")
        print()
        print(f"  Example t=70:")
        print(f"    kill {step70['killed']}  →  born {step70['born']}")
        print(f"    {g70:064x}")
        print(f"  → {kill_and_next_msb(g70):064x}")
        print()
        print(f"  NEXT after ORIG: {nxt:064x}")
        print(f"  pub={compress_pubkey(scalar_mul(nxt))}")
        print("\nWrote output/sparse_key_decision.json")
        print("Wrote output/sparse_key_decision.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
