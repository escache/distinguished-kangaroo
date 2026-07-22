#!/usr/bin/env python3
"""
Sparse key program — grow-from-right with nested previous-key tails.

Center marker (0x38) starts on the right and slides left. Each step:
  - MSB and center move one bit left
  - the entire previous key becomes the new tail
  - bit-length grows by +1

  next(prev) = 2^(msb+1) + 0x38·2^(center+1) + prev
  where msb = bit_length(prev)-1, center = msb - 128

ORIG is the known seed. Next after ORIG uses ORIG itself as the tail.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kangaroo_solver.secp256k1 import N as CURVE_N, compress_pubkey, scalar_mul

ORIG_HEX = "1000000000000000000000000000000380000000000000000000000000000031"
ORIG = int(ORIG_HEX, 16)
MID = 0x38
GAP = 128


def next_key(prev: int) -> int:
    """Slide center/MSB one bit left; nest prev as the new tail (+1 bit length)."""
    if prev <= 0:
        raise ValueError("prev must be positive")
    msb = prev.bit_length() - 1
    center = msb - GAP
    if center < 0:
        # too small for mid block — just add new MSB above prev
        return (1 << (msb + 1)) + prev
    return (1 << (msb + 1)) + MID * (1 << (center + 1)) + prev


def bit_positions(n: int) -> list[int]:
    return sorted(i for i in range(n.bit_length() + 1) if (n >> i) & 1)


def describe(k: int, label: str = "") -> dict:
    msb = k.bit_length() - 1
    center = msb - GAP
    return {
        "label": label,
        "key_hex": f"{k:064x}",
        "bit_length": k.bit_length(),
        "popcount": k.bit_count(),
        "msb_bit": msb,
        "center_low_bit": center if center >= 0 else None,
        "tail_is_previous_key": True,
        "bit_positions": bit_positions(k),
        "pubkey": compress_pubkey(scalar_mul(k)) if 0 < k < CURVE_N else None,
        "is_orig": k == ORIG,
        "valid_scalar": 0 < k < CURVE_N,
    }


def chain_from(seed: int, steps: int) -> list[int]:
    out = [seed]
    cur = seed
    for _ in range(steps):
        cur = next_key(cur)
        out.append(cur)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--steps", type=int, default=5, help="steps after ORIG")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    # Verify ORIG structure
    assert ORIG == (1 << 252) + MID * (1 << 124) + 0x31

    seq = chain_from(ORIG, args.steps)
    assert seq[0] == ORIG
    nxt = seq[1]
    assert nxt.bit_length() == ORIG.bit_length() + 1
    assert nxt == (1 << 253) + MID * (1 << 125) + ORIG

    descriptions = [describe(seq[0], "ORIG / seed")]
    for i, k in enumerate(seq[1:], 1):
        descriptions.append(describe(k, f"step +{i} (tail = previous key)"))

    report = {
        "decision": "grow_from_right_nested_tail",
        "process": {
            "center_marker": "0x38 block",
            "starts": "right (LSB side), slides left",
            "tail": "entire previous key (nested)",
            "bit_length": "+1 per step",
            "recurrence": "next(prev) = 2^(msb+1) + 0x38·2^(center+1) + prev",
            "msb": "bit_length(prev)-1",
            "center": "msb - 128",
        },
        "orig_hex": ORIG_HEX,
        "next_after_orig": descriptions[1],
        "chain": descriptions,
    }

    out = Path("output/sparse_key_decision.json")
    out.write_text(json.dumps(report, indent=2))

    md_lines = [
        "# Sparse key program — locked decision",
        "",
        "**Rule:** center slides left; **new tail = previous key**; bit-length +1",
        "",
        "```",
        "next(prev) = 2^(msb+1) + 0x38·2^(center+1) + prev",
        "  msb    = bit_length(prev) - 1",
        "  center = msb - 128",
        "```",
        "",
        "## Process",
        "",
        "1. Center marker (`0x38`) sits GAP=128 bits below the MSB.",
        "2. Each step: MSB and center move **one bit left**.",
        "3. **New tail = the entire previous key** (nested under the new structure).",
        "4. Bit-length grows by **+1**.",
        "",
        "```",
        "LEFT (MSB)                              RIGHT (LSB)",
        "",
        "ORIG:   [1 @ 252] .... [0x38 @ 124] .... [0x31]",
        "NEXT:   [1 @ 253] ... [0x38 @ 125] .... [===== entire ORIG =====]",
        " +2:    [1 @ 254] .. [0x38 @ 126] .... [===== entire NEXT =====]",
        "```",
        "",
        "## Next key after ORIG",
        "",
        f"- bit_length: {nxt.bit_length()} (ORIG was {ORIG.bit_length()}, +1)",
        f"- popcount: {nxt.bit_count()}",
        f"- hex: `{nxt:064x}`",
        f"- pubkey: `{compress_pubkey(scalar_mul(nxt))}`",
        "",
        "## Chain",
        "",
        "| step | bits | pop | key (short) |",
        "|------|------|-----|-------------|",
    ]
    for i, k in enumerate(seq):
        short = f"{k:064x}"
        short = short[:18] + "…" + short[-10:]
        label = "ORIG" if i == 0 else f"+{i}"
        md_lines.append(f"| {label} | {k.bit_length()} | {k.bit_count()} | `{short}` |")
    md_lines.append("")

    Path("output/sparse_key_decision.md").write_text("\n".join(md_lines) + "\n")

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("Sparse key — nested previous-key tail (LOCKED)")
        print("  next(prev) = 2^(msb+1) + 0x38·2^(center+1) + prev")
        print(f"  ORIG bits={ORIG.bit_length()}")
        print(f"\n  NEXT (+1 bit, tail=ORIG):")
        print(f"    bits={nxt.bit_length()} pop={nxt.bit_count()}")
        print(f"    key={nxt:064x}")
        print(f"    pub={compress_pubkey(scalar_mul(nxt))}")
        print(f"\nWrote {out}")
        print(f"Wrote output/sparse_key_decision.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
