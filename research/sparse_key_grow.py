#!/usr/bin/env python3
"""
Sparse key program — reverse chain that outputs ALL known puzzle keys.

Primary output: every solved Bitcoin puzzle private key, in REVERSE order
(highest bit-length → seed).

Also emits the sparse grow reverse chain (tip → ORIG → grow(0) → key#6),
and annotates where known keys connect (#6 = seed tail, #70 low6=0x31, …).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.secp256k1 import N as CURVE_N, compress_pubkey, scalar_mul

ORIG_HEX = "1000000000000000000000000000000380000000000000000000000000000031"
ORIG = int(ORIG_HEX, 16)
MID = 0x38
LOW = 0x31
GAP = 128
ORIG_T = 124


def grow(t: int) -> int:
    return (1 << (GAP + t)) + MID * (1 << t) + LOW


def reverse_step(k: int) -> int:
    s = k + LOW
    if s & 1:
        raise ValueError(f"not on grow chain: {k:#x}")
    return s >> 1


def forward_step(k: int) -> int:
    return 2 * k - LOW


def nested_next(prev: int) -> int:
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


def bit_positions(n: int) -> list[int]:
    return sorted(i for i in range(n.bit_length() + 1) if (n >> i) & 1)


def load_known_keys() -> list[dict]:
    """All solved puzzle keys, reverse order (130 → 1)."""
    rows = []
    for p in sorted(load_puzzles(), key=lambda x: -x.number):
        if not p.private_key:
            continue
        k = int(p.private_key, 16)
        notes = []
        if k == LOW:
            notes.append("SEED tail of ORIG / grow chain")
        if (k & 0x3F) == LOW:
            notes.append("low6=0x31 (same fingerprint as seed)")
        if k == ORIG:
            notes.append("equals ORIG sparse key")
        # strip-msb walk hits seed?
        x = k
        steps_to_seed = None
        for s in range(k.bit_length() + 2):
            if x == LOW:
                steps_to_seed = s
                break
            if x <= 1:
                break
            x -= 1 << (x.bit_length() - 1)
        if steps_to_seed is not None and k != LOW:
            notes.append(f"strip_msb reaches seed #6 in {steps_to_seed} steps")

        rows.append({
            "puzzle": p.number,
            "bits": p.bits,
            "key_hex": f"{k:064x}",
            "bit_length": k.bit_length(),
            "popcount": k.bit_count(),
            "msb": k.bit_length() - 1,
            "bit_positions": bit_positions(k),
            "range_min": f"{p.range_min:#x}",
            "range_max": f"{p.range_max:#x}",
            "address": p.address,
            "pubkey": p.public_key or (compress_pubkey(scalar_mul(k)) if 0 < k < CURVE_N else None),
            "notes": notes,
            "is_seed": k == LOW,
        })
    return rows


def sparse_reverse_chain() -> list[dict]:
    """tip → ORIG → grow(123)..grow(0) → seed #6"""
    out = []
    tip = nested_next(ORIG)
    out.append({"label": "tip=nested_next(ORIG)", "key_hex": f"{tip:064x}", "bit_length": tip.bit_length()})
    assert nested_prev(tip) == ORIG
    out.append({"label": "ORIG=grow(124)", "key_hex": ORIG_HEX, "bit_length": 253, "known_puzzle": 6, "note": "tail=key#6"})
    k = ORIG
    for t in range(ORIG_T - 1, -1, -1):
        k = reverse_step(k)
        assert k == grow(t)
        out.append({"label": f"grow({t})", "key_hex": f"{k:064x}", "bit_length": k.bit_length()})
    out.append({"label": "seed=key#6", "key_hex": f"{LOW:064x}", "bit_length": 6, "known_puzzle": 6})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--head", type=int, default=12)
    args = ap.parse_args()

    known = load_known_keys()
    sparse = sparse_reverse_chain()

    report = {
        "process": "reverse_chain_known_keys",
        "direction": "highest known puzzle → … → seed #1 / #6",
        "known_key_count": len(known),
        "known_keys_reverse": known,
        "sparse_grow_reverse": sparse,
        "links": {
            "seed_tail": "Bitcoin puzzle #6 = 0x31 = ORIG/grow tail",
            "ORIG": ORIG_HEX,
            "reverse_grow_step": "(k + 0x31) / 2",
            "forward_bit_op": "kill one bit; next bit := prev MSB (=1)",
        },
    }

    out_json = Path("output/sparse_key_reverse_chain.json")
    out_json.write_text(json.dumps(report, indent=2))

    # Human-readable: ALL known keys in reverse
    lines = [
        "ALL KNOWN PUZZLE KEYS (reverse order: high → low)",
        f"count={len(known)}",
        "",
        f"{'#':>4}  {'bits':>4}  {'pop':>3}  key                                                              notes",
        "-" * 120,
    ]
    for e in known:
        notes = "; ".join(e["notes"]) if e["notes"] else ""
        lines.append(f"{e['puzzle']:4d}  {e['bits']:4d}  {e['popcount']:3d}  {e['key_hex']}  {notes}")
    lines.append("")
    lines.append("SPARSE GROW REVERSE (tip → seed #6)")
    lines.append(f"count={len(sparse)}")
    for i, e in enumerate(sparse):
        extra = f"  known=#{e['known_puzzle']}" if e.get("known_puzzle") else ""
        lines.append(f"{i:4d}  bits={e['bit_length']:3d}  {e['label']:28s}  {e['key_hex']}{extra}")

    out_txt = Path("output/sparse_key_reverse_chain.txt")
    out_txt.write_text("\n".join(lines) + "\n")

    # Update decision md
    Path("output/sparse_key_decision.md").write_text(
        "\n".join(
            [
                "# Reverse chain — all known keys",
                "",
                f"Outputs **all {len(known)} known Bitcoin puzzle private keys** in reverse order",
                f"(#{known[0]['puzzle']} → … → #{known[-1]['puzzle']}).",
                "",
                "## Known-key reverse chain (head)",
                "",
                "| puzzle | bits | key | notes |",
                "|--------|------|-----|-------|",
            ]
            + [
                f"| {e['puzzle']} | {e['bits']} | `{e['key_hex'][:20]}…` | {'; '.join(e['notes'])} |"
                for e in known[: args.head]
            ]
            + [
                "| … | … | … | … |",
            ]
            + [
                f"| {e['puzzle']} | {e['bits']} | `{e['key_hex'][:20]}…` | {'; '.join(e['notes'])} |"
                for e in known[-6:]
            ]
            + [
                "",
                "## Sparse grow reverse (linked)",
                "",
                "```",
                "tip → ORIG → grow(123) → … → grow(0) → seed key#6=0x31",
                "reverse_step: (k + 0x31) / 2",
                "```",
                "",
                f"Full dump: `{out_txt}`",
                "",
            ]
        )
    )

    if args.json:
        print(json.dumps({"known_key_count": len(known), "keys": known}, indent=2))
    else:
        print(f"Reverse chain — ALL {len(known)} known puzzle keys (high → low)")
        print()
        for e in known[: args.head]:
            notes = f"  ({'; '.join(e['notes'])})" if e["notes"] else ""
            print(f"  #{e['puzzle']:3d}  bits={e['bits']:3d}  pop={e['popcount']:3d}  {e['key_hex']}{notes}")
        print(f"  ... ({len(known) - args.head - 6} more)")
        for e in known[-6:]:
            notes = f"  ({'; '.join(e['notes'])})" if e["notes"] else ""
            print(f"  #{e['puzzle']:3d}  bits={e['bits']:3d}  pop={e['popcount']:3d}  {e['key_hex']}{notes}")
        print(f"\nWrote {out_txt}")
        print(f"Wrote {out_json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
