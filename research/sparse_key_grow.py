#!/usr/bin/env python3
"""
Sparse key program — locked grow-from-right model.

Center marker (0x38 block) starts at the LSB (right), slides left by 1 each
step, reasserts tail 0x31 on the right, and bit-length grows by +1.

  key(t) = 2^(128+t) + 0x38·2^t + 0x31
  recurrence: key(t+1) = 2·key(t) − 0x31

ORIG = key(124). Next after ORIG = key(125).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kangaroo_solver.secp256k1 import N as CURVE_N, compress_pubkey, scalar_mul

ORIG_HEX = "1000000000000000000000000000000380000000000000000000000000000031"
ORIG = int(ORIG_HEX, 16)
MID, LOW = 0x38, 0x31
GAP = 128  # MSB always GAP bits above mid low-bit
ORIG_T = 124
MAX_T = 127  # bit_length at t=127 is 256


def grow(t: int) -> int:
    """Center at bit t, MSB at 128+t, tail LOW fixed at right."""
    if t < 0:
        raise ValueError(t)
    return (1 << (GAP + t)) + MID * (1 << t) + LOW


def next_key(prev: int) -> int:
    """One step left: center/MSB << 1, reassert tail LOW → +1 bit length."""
    return 2 * prev - LOW


def bit_positions(n: int) -> list[int]:
    return sorted(i for i in range(n.bit_length() + 1) if (n >> i) & 1)


def describe(t: int) -> dict:
    v = grow(t)
    return {
        "t": t,
        "key_hex": f"{v:064x}",
        "bit_length": v.bit_length(),
        "popcount": v.bit_count(),
        "center_low_bit": t,          # lowest bit of 0x38 block
        "center_bits": [t + i for i in range(6) if (MID >> i) & 1],  # 3,4,5 relative → t+3,t+4,t+5
        "msb_bit": GAP + t,
        "tail": hex(LOW),
        "bit_positions": bit_positions(v),
        "pubkey": compress_pubkey(scalar_mul(v)) if 0 < v < CURVE_N else None,
        "is_orig": v == ORIG,
        "valid_scalar": 0 < v < CURVE_N,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--from", dest="t0", type=int, default=0)
    ap.add_argument("--to", dest="t1", type=int, default=MAX_T)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    assert grow(ORIG_T) == ORIG
    assert next_key(grow(0)) == grow(1)
    assert next_key(ORIG) == grow(ORIG_T + 1)

    seq = [describe(t) for t in range(args.t0, args.t1 + 1)]
    nxt = describe(ORIG_T + 1)

    report = {
        "decision": "grow_from_right",
        "formula": "key(t) = 2^(128+t) + 0x38·2^t + 0x31",
        "recurrence": "key(t+1) = 2·key(t) − 0x31",
        "process": {
            "center_marker": "0x38 block",
            "starts": "right (LSB), center_low_bit=0 at t=0",
            "moves": "left by 1 bit each step (center_low_bit = t)",
            "tail": "reasserted as 0x31 on the right every step",
            "bit_length": "grows by +1 each step (129 → 256)",
        },
        "orig_at_t": ORIG_T,
        "orig_hex": ORIG_HEX,
        "next_after_orig": nxt,
        "sequence": seq,
    }

    out = Path("output/sparse_key_decision.json")
    out.write_text(json.dumps(report, indent=2))

    md = Path("output/sparse_key_decision.md")
    lines = [
        "# Sparse key program — locked decision",
        "",
        "**Rule:** grow-from-right (center slides left, tail reasserted, +1 bit)",
        "",
        "```",
        "key(t) = 2^(128+t) + 0x38·2^t + 0x31",
        "key(t+1) = 2·key(t) − 0x31",
        "```",
        "",
        "## Process",
        "",
        "1. **Center marker** (`0x38` block) starts at the **right** (LSB, `t=0`).",
        "2. Each step it moves **one bit left** (toward MSB).",
        "3. Moving left **reasserts tail `0x31`** on the right.",
        "4. Bit-length grows by **+1**.",
        f"5. **ORIG** = `key({ORIG_T})` (253 bits).",
        f"6. **Next key** = `key({ORIG_T + 1})` (254 bits).",
        "",
        "```",
        "bit index →  high (LEFT) .............................. low (RIGHT)",
        "",
        "t=0     [MSB@128] ........ [0x38@0]  overlap/create tail 0x31",
        "t=1     [MSB@129] ....... [0x38@1] ................. 0x31",
        "t=2     [MSB@130] ...... [0x38@2] .................. 0x31",
        "  …",
        f"t={ORIG_T}   [MSB@252] .... [0x38@124] ................ 0x31  ← ORIG",
        f"t={ORIG_T+1}   [MSB@253] ... [0x38@125] ................ 0x31  ← NEXT",
        "```",
        "",
        "## Next key after ORIG",
        "",
        f"- t = {nxt['t']}",
        f"- bit_length = {nxt['bit_length']} (+1 from ORIG)",
        f"- center_low_bit = {nxt['center_low_bit']}",
        f"- hex: `{nxt['key_hex']}`",
        f"- pubkey: `{nxt['pubkey']}`",
        "",
        "## Checkpoints",
        "",
        "| t | bits | center@ | msb@ | key (short) |",
        "|---|------|---------|------|-------------|",
    ]
    for t in [0, 1, 2, 10, 50, 100, 124, 125, 126, 127]:
        if args.t0 <= t <= args.t1:
            r = describe(t)
            short = r["key_hex"][:16] + "…" + r["key_hex"][-8:]
            mark = " ← ORIG" if r["is_orig"] else (" ← NEXT" if t == ORIG_T + 1 else "")
            lines.append(
                f"| {t} | {r['bit_length']} | {r['center_low_bit']} | {r['msb_bit']} | `{short}`{mark} |"
            )
    lines.append("")
    md.write_text("\n".join(lines) + "\n")

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("Sparse key — grow-from-right (LOCKED)")
        print(f"  formula: key(t) = 2^(128+t) + 0x38·2^t + 0x31")
        print(f"  step:    key(t+1) = 2·key(t) − 0x31   (+1 bit)")
        print(f"  ORIG at t={ORIG_T} ({ORIG.bit_length()} bits)")
        print(f"\n  NEXT (t={nxt['t']}):")
        print(f"    bits={nxt['bit_length']}  center@{nxt['center_low_bit']}  msb@{nxt['msb_bit']}")
        print(f"    key={nxt['key_hex']}")
        print(f"    pub={nxt['pubkey']}")
        print(f"\nWrote {out}")
        print(f"Wrote {md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
