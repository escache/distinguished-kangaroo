#!/usr/bin/env python3
"""
Sparse key peel/grow tree rooted at ORIG.

Uses previous-as-tail only (never a fixed 0x31 constant):

  next(prev, msb) = 2^msb + mid(msb) + prev
  prev(k)         = k - 2^msb - mid(msb)   where msb = bit_length(k)-1
  mid(msb)        = 0x38 << (msb-128) if msb >= 128 else 0

Walks ORIG fully backwards to 0 and forwards until bit_length > 256.
Annotates any peel/grow node that equals a known BTC puzzle key.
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
GAP = 128


def mid_block(msb_pos: int) -> int:
    center = msb_pos - GAP
    if center < 0:
        return 0
    return MID << center


def next_key(prev: int, *, msb_pos: int) -> int:
    return (1 << msb_pos) + mid_block(msb_pos) + prev


def peel(k: int) -> tuple[int, int, int]:
    """Return (prev, msb_pos, mid). Raises if peel would go negative."""
    if k <= 0:
        raise ValueError("cannot peel non-positive")
    msb_pos = k.bit_length() - 1
    mid = mid_block(msb_pos)
    prev = k - (1 << msb_pos) - mid
    if prev < 0:
        raise ValueError(f"negative peel: k={k:#x} msb={msb_pos} mid={mid:#x}")
    return prev, msb_pos, mid


def describe(k: int, *, label: str, direction: str, depth: int, **extra) -> dict:
    pub = None
    if 0 < k < CURVE_N:
        pub = compress_pubkey(scalar_mul(k))
    d = {
        "label": label,
        "direction": direction,
        "depth": depth,
        "key_hex": f"{k:064x}",
        "key_hex_compact": f"{k:x}",
        "bit_length": k.bit_length() if k else 0,
        "popcount": k.bit_count() if k else 0,
        "pubkey": pub,
        "valid_scalar": 0 < k < CURVE_N,
    }
    d.update(extra)
    return d


def match_puzzles(k: int, by_key: dict[int, int]) -> list[int]:
    n = by_key.get(k)
    return [n] if n is not None else []


def reverse_chain(start: int, by_key: dict[int, int]) -> list[dict]:
    """Peel start → … → 0 (or stop on error)."""
    nodes: list[dict] = []
    k = start
    depth = 0
    while k > 0:
        try:
            prev, msb, mid = peel(k)
        except ValueError as exc:
            nodes.append(describe(
                k,
                label=f"peel_stop@{depth}",
                direction="reverse",
                depth=depth,
                error=str(exc),
                puzzle_matches=match_puzzles(k, by_key),
            ))
            break
        rebuilt = next_key(prev, msb_pos=msb)
        nodes.append(describe(
            k,
            label="ORIG" if k == ORIG and depth == 0 else f"peel[{depth}]",
            direction="reverse",
            depth=depth,
            msb_pos=msb,
            mid_hex=hex(mid),
            prev_hex=f"{prev:x}",
            rebuild_ok=rebuilt == k,
            puzzle_matches=match_puzzles(k, by_key),
        ))
        k = prev
        depth += 1
        if depth > 512:
            break
    if k == 0:
        nodes.append(describe(
            0,
            label="zero",
            direction="reverse",
            depth=depth,
            puzzle_matches=[],
        ))
    return nodes


def forward_chain(start: int, by_key: dict[int, int], *, max_bits: int = 256) -> list[dict]:
    """Grow start → next(prev=start) → … while bit_length <= max_bits."""
    nodes: list[dict] = [
        describe(
            start,
            label="ORIG",
            direction="forward",
            depth=0,
            puzzle_matches=match_puzzles(start, by_key),
            note="seed of forward chain",
        )
    ]
    k = start
    depth = 0
    while True:
        msb = k.bit_length()  # one bit above current MSB
        nxt = next_key(k, msb_pos=msb)
        depth += 1
        if nxt.bit_length() > max_bits:
            nodes.append(describe(
                nxt,
                label=f"forward[{depth}]_overflow",
                direction="forward",
                depth=depth,
                msb_pos=msb,
                mid_hex=hex(mid_block(msb)),
                prev_tail="full previous key",
                puzzle_matches=match_puzzles(nxt, by_key),
                note=f"bit_length {nxt.bit_length()} > {max_bits}; stop",
            ))
            break
        # round-trip check
        p, _, _ = peel(nxt)
        nodes.append(describe(
            nxt,
            label=f"forward[{depth}]",
            direction="forward",
            depth=depth,
            msb_pos=msb,
            mid_hex=hex(mid_block(msb)),
            prev_tail="full previous key",
            peel_recovers_prev=p == k,
            puzzle_matches=match_puzzles(nxt, by_key),
        ))
        k = nxt
        if depth > 64:
            break
    return nodes


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    puzzles = list(load_puzzles())
    by_key = {int(p.private_key, 16): p.number for p in puzzles if p.private_key}

    # sanity: ORIG closed form
    assert next_key(0x31, msb_pos=252) == ORIG
    assert peel(ORIG)[0] == 0x31

    rev = reverse_chain(ORIG, by_key)
    fwd = forward_chain(ORIG, by_key)

    puzzle_hits = sorted({
        n
        for node in rev + fwd
        for n in node.get("puzzle_matches", [])
    })

    # Also peel every known BTC key once and see if prev equals another known key
    consecutive_peels = []
    for p in sorted((x for x in puzzles if x.private_key), key=lambda x: x.number):
        k = int(p.private_key, 16)
        try:
            prev, msb, mid = peel(k)
        except ValueError:
            continue
        hit = by_key.get(prev)
        consecutive_peels.append({
            "puzzle": p.number,
            "key_hex": f"{k:x}",
            "prev_hex": f"{prev:x}",
            "msb_pos": msb,
            "mid_hex": hex(mid),
            "prev_is_puzzle": hit,
            "prev_is_exact_n_minus_1": hit == p.number - 1,
        })
    exact_n_minus_1 = [r for r in consecutive_peels if r["prev_is_exact_n_minus_1"]]

    report = {
        "rule": "next(prev,msb)=2^msb+mid(msb)+prev; peel reverses that",
        "mid": "0x38<<(msb-128) if msb>=128 else 0",
        "root": {
            "ORIG": ORIG_HEX,
            "pubkey": compress_pubkey(scalar_mul(ORIG)),
            "closed_form": "2^252 + 0x38*2^124 + 0x31",
        },
        "reverse_peel_ORIG_to_zero": rev,
        "forward_grow_ORIG_to_256": fwd,
        "puzzle_keys_appearing_in_sparse_tree": puzzle_hits,
        "btc_single_peel_summary": {
            "keys_peeled": len(consecutive_peels),
            "exact_prev_equals_puzzle_n_minus_1": len(exact_n_minus_1),
            "exact_pairs": [
                {"n": r["puzzle"], "prev_puzzle": r["prev_is_puzzle"]}
                for r in exact_n_minus_1
            ],
            "note": (
                "Sparse peel on arbitrary BTC keys rarely recovers key(n-1); "
                "ORIG tree only hits #6 among known puzzles."
            ),
        },
    }

    out_json = Path("output/sparse_key_peel_tree.json")
    out_txt = Path("output/sparse_key_peel_tree.txt")
    out_json.write_text(json.dumps(report, indent=2))

    lines = [
        "SPARSE PEEL / GROW TREE (prev = previous key, not fixed 0x31)",
        "",
        f"ROOT ORIG = {ORIG_HEX}",
        f"      pub  = {compress_pubkey(scalar_mul(ORIG))}",
        f"      form = 2^252 + 0x38·2^124 + 0x31",
        "",
        "=== REVERSE: ORIG → … → 0 ===",
    ]
    for node in rev:
        hits = node.get("puzzle_matches") or []
        hit_s = f"  BTC#{hits[0]}" if hits else ""
        mid = node.get("mid_hex", "")
        prev = node.get("prev_hex", "")
        extra = ""
        if mid or prev:
            extra = f"  mid={mid}  → prev={prev}"
        lines.append(
            f"  [{node['depth']:3d}] bits={node['bit_length']:3d}  "
            f"{node['key_hex_compact']}{hit_s}{extra}"
        )

    lines += ["", "=== FORWARD: ORIG → … (stop when >256 bits) ==="]
    for node in fwd:
        hits = node.get("puzzle_matches") or []
        hit_s = f"  BTC#{hits[0]}" if hits else ""
        mid = node.get("mid_hex", "")
        note = node.get("note", "")
        extra = f"  mid={mid}" if mid else ""
        if note:
            extra += f"  ({note})"
        lines.append(
            f"  [{node['depth']:3d}] bits={node['bit_length']:3d}  "
            f"{node['key_hex']}{hit_s}{extra}"
        )
        if node.get("pubkey"):
            lines.append(f"         pub={node['pubkey']}")

    lines += [
        "",
        f"Puzzle keys inside sparse tree: {puzzle_hits or 'none besides via peel→#6'}",
        f"BTC keys where peel(key n) == key(n-1): "
        f"{len(exact_n_minus_1)} → {[r['puzzle'] for r in exact_n_minus_1]}",
        "",
        "This dump is the sparse ORIG chain only — not a listing of CSV puzzle keys.",
    ]
    out_txt.write_text("\n".join(lines) + "\n")

    # Keep decision notes honest about what the tree is
    Path("output/sparse_key_decision.md").write_text(
        "\n".join([
            "# Sparse ORIG peel/grow tree",
            "",
            "Rule: `next(prev) = 2^msb + mid + prev` (previous key as tail).",
            "",
            "## Reverse (ORIG → 0)",
            "",
            "```",
            "ORIG → 0x31 (= BTC #6) → 0x11 → 0x1 → 0",
            "```",
            "",
            "## Forward (ORIG → overflow)",
            "",
            "Each step nests the full previous sparse key; first step after ORIG:",
            "",
            "```",
            "3000000000000000000000000000000a80000000000000000000000000000031",
            "```",
            "",
            "Full dump: `output/sparse_key_peel_tree.txt`",
            "",
            "## vs Bitcoin puzzles",
            "",
            f"- Sparse tree hits known puzzle key(s): {puzzle_hits}",
            f"- peel(key n)==key(n-1) on solved BTC set: "
            f"{[r['puzzle'] for r in exact_n_minus_1]}",
            "- Do not treat CSV puzzle listings as sparse derivation.",
            "",
        ])
    )
    Path("output/sparse_key_decision.json").write_text(json.dumps({
        "focus": "sparse_ORIG_peel_grow_tree",
        "puzzle_hits_in_tree": puzzle_hits,
        "exact_btc_consecutive_peels": [r["puzzle"] for r in exact_n_minus_1],
        "artifacts": [
            "output/sparse_key_peel_tree.json",
            "output/sparse_key_peel_tree.txt",
        ],
    }, indent=2))

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(out_txt.read_text())
        print(f"Wrote {out_json}")
        print(f"Wrote {out_txt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
