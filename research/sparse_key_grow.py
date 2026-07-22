#!/usr/bin/env python3
"""
Sparse key program — derived by working BACKWARDS.

Discovery
---------
Peeling ORIG with the nested-tail inverse:

  ORIG - 2^252 - 0x38·2^124  =  0x31  =  Bitcoin puzzle key #6

So ORIG is one structured placement of center+MSB over previous key #6:

  ORIG = 2^252 + 0x38·2^124 + key#6

The 70th grow-key (and every grow(t)) keeps that same tail 0x31 and walks
backwards via:

  key(t) = (key(t+1) + 0x31) / 2

i.e. center slides toward the LSB when going back; toward the MSB when going
forward; bit-length changes by ±1.

After ORIG, the tail becomes the entire previous key (nested):

  next(prev) = 2^(msb+1) + 0x38·2^(center+1) + prev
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
LOW = 0x31  # == Bitcoin puzzle #6
GAP = 128
ORIG_T = 124  # grow index of ORIG
SEED_PUZZLE = 6


def grow(t: int) -> int:
    """Center at bit t (from the right), MSB at 128+t, tail = key#6 = 0x31."""
    return (1 << (GAP + t)) + MID * (1 << t) + LOW


def grow_prev(k: int) -> int:
    """One step BACKWARDS: center slides right, bit-length −1."""
    return (k + LOW) // 2


def grow_next(k: int) -> int:
    """One step FORWARDS with fixed tail 0x31: center slides left, bit-length +1."""
    return 2 * k - LOW


def nested_next(prev: int) -> int:
    """Center/MSB slide left; entire previous key becomes the new tail."""
    msb = prev.bit_length() - 1
    center = msb - GAP
    if center < 0:
        return (1 << (msb + 1)) + prev
    return (1 << (msb + 1)) + MID * (1 << (center + 1)) + prev


def nested_prev(k: int) -> int:
    """Inverse of nested_next (peel MSB + mid block → recover tail key)."""
    msb = k.bit_length() - 1
    center = msb - GAP
    if center < 0:
        return k - (1 << msb)
    return k - (1 << msb) - MID * (1 << center)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--from-t", type=int, default=70, help="grow index to walk back from")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    # --- verify backward discoveries ---
    p6 = get_puzzle(SEED_PUZZLE)
    assert p6 and int(p6.private_key, 16) == LOW
    assert nested_prev(ORIG) == LOW
    assert grow(ORIG_T) == ORIG
    assert grow(args.from_t) == grow(args.from_t)

    # Walk back from t=70 to t=0
    back = []
    k = grow(args.from_t)
    for t in range(args.from_t, -1, -1):
        assert k == grow(t)
        back.append({"t": t, "key_hex": f"{k:064x}", "bit_length": k.bit_length()})
        if t == 0:
            break
        k = grow_prev(k)

    nxt = nested_next(ORIG)
    assert nxt.bit_length() == ORIG.bit_length() + 1
    assert nested_prev(nxt) == ORIG

    report = {
        "decision": "backward_from_key70_and_ORIG",
        "discoveries": {
            "ORIG_peels_to": {
                "value": hex(LOW),
                "bitcoin_puzzle": SEED_PUZZLE,
                "formula": "ORIG - 2^252 - 0x38·2^124 = 0x31 = key#6",
            },
            "grow_70_walks_back": {
                "recurrence": "key(t) = (key(t+1) + 0x31) / 2",
                "from_t": args.from_t,
                "to_t": 0,
                "verified_steps": args.from_t,
            },
            "btc_70_low6": {
                "note": "Bitcoin puzzle #70 also has low 6 bits = 0x31 (same tail fingerprint)",
                "key": get_puzzle(70).private_key if get_puzzle(70) else None,
            },
        },
        "process": {
            "seed_tail": "Bitcoin key #6 = 0x31",
            "phase1_fixed_tail": "key(t)=2^(128+t)+0x38·2^t+0x31 ; center starts RIGHT, slides LEFT; +1 bit",
            "ORIG_at": f"t={ORIG_T}",
            "phase2_nested_tail": "after ORIG: next=2^(msb+1)+0x38·2^(center+1)+prev  (prev = full previous key)",
        },
        "grow_at_70": {"t": 70, "key_hex": f"{grow(70):064x}", "bit_length": grow(70).bit_length()},
        "ORIG": {"t": ORIG_T, "key_hex": ORIG_HEX, "bit_length": 253, "pubkey": compress_pubkey(scalar_mul(ORIG))},
        "next_after_ORIG": {
            "key_hex": f"{nxt:064x}",
            "bit_length": nxt.bit_length(),
            "popcount": nxt.bit_count(),
            "tail": "entire ORIG",
            "pubkey": compress_pubkey(scalar_mul(nxt)),
            "valid_scalar": 0 < nxt < CURVE_N,
        },
        "walkback_from_70": back[:5] + ["..."] + back[-3:],
    }

    out = Path("output/sparse_key_decision.json")
    out.write_text(json.dumps(report, indent=2))

    md = Path("output/sparse_key_decision.md")
    md.write_text(
        "\n".join(
            [
                "# Sparse key program — derived backwards",
                "",
                "## Working backwards",
                "",
                "### From ORIG",
                "",
                "```",
                "ORIG - 2^252 - 0x38·2^124  =  0x31  =  Bitcoin puzzle #6",
                "```",
                "",
                "So **previous key (tail) = #6**.",
                "",
                "```",
                "ORIG = 2^252 + 0x38·2^124 + key#6",
                "```",
                "",
                "### From the 70th grow-key",
                "",
                "```",
                "key(t) = (key(t+1) + 0x31) / 2",
                "```",
                "",
                f"Walking back from `grow(70)` → `grow(0)` verifies **{args.from_t} steps**.",
                "Center marker moves toward the right when going back; toward the left when going forward.",
                "Bit-length changes by ±1 each step. Tail stays `0x31` (= key #6).",
                "",
                "Note: Bitcoin puzzle **#70** also ends with low-6 bits `0x31` (same fingerprint).",
                "",
                "## Process (forward)",
                "",
                "```",
                "LEFT (MSB)                              RIGHT (LSB)",
                "",
                "t=0     [MSB@128] .................... [0x38@0]  tail=key#6=0x31",
                "t=70    [MSB@198] .......... [0x38@70] ........ 0x31",
                "t=124   [MSB@252] .... [0x38@124] ............ 0x31  ← ORIG",
                "NEXT    [MSB@253] ... [0x38@125] .... [===== entire ORIG =====]",
                "```",
                "",
                "## Next key after ORIG",
                "",
                f"- hex: `{nxt:064x}`",
                f"- bits: {nxt.bit_length()} (+1)",
                f"- tail: entire ORIG (nested previous key)",
                f"- pubkey: `{compress_pubkey(scalar_mul(nxt))}`",
                "",
            ]
        )
    )

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("Sparse key — derived BACKWARDS from ORIG / grow(70)")
        print()
        print("  ORIG − 2^252 − 0x38·2^124 = 0x31 = Bitcoin key #6")
        print(f"  grow({args.from_t}) walks back {args.from_t} steps via (k+0x31)/2 ✓")
        print()
        print("  NEXT after ORIG (tail = ORIG):")
        print(f"    {nxt:064x}")
        print(f"    pub={compress_pubkey(scalar_mul(nxt))}")
        print(f"\nWrote {out}")
        print(f"Wrote {md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
