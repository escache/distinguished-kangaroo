#!/usr/bin/env python3
"""
XOR + previous-as-tail model for the sparse program.

Idea
----
The sliding "frame" is only MSB + mid window (no tail baked in):

  frame(t) = 2^(252-t)  XOR  (0x38 << (124-t))

The previous key is the new tail operand — combined by XOR, not addition:

  next(prev, t) = frame(t) XOR prev

Why this fits the diagram
-------------------------
- Fixed-tail co-shift is the special case prev=0x31:
    key(t) = frame(t) XOR 0x31
- Consecutive co-shifts differ by a sliding XOR delta (tails cancel):
    key(t) XOR key(t+1) = frame(t) XOR frame(t+1)
- When prev is the full previous key, the low bits of `next` carry that key
  wherever frame has zeros; where frame and prev overlap, bits XOR (not add).

ORIG check
----------
  frame(0) XOR 0x31 = ORIG
  peel via XOR: ORIG XOR frame(0) = 0x31

Left of ORIG (k=-1) with prev=ORIG (not fixed 0x31):
  frame(-1) XOR ORIG = 3000…0480…0031
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.secp256k1 import N as CURVE_N, compress_pubkey, scalar_mul, verify_private_key

ORIG = int("1000000000000000000000000000000380000000000000000000000000000031", 16)
MID = 0x38
TAIL0 = 0x31
MSB0 = 252
CENTER0 = 124


def frame(t: int) -> int:
    """Sliding MSB + mid window (no tail)."""
    msb = MSB0 - t
    center = CENTER0 - t
    if msb < 0 or center < 0:
        raise ValueError(f"t={t} out of range")
    return (1 << msb) ^ (MID << center)


def step(prev: int, t: int) -> int:
    """Previous key becomes the XOR tail operand."""
    return frame(t) ^ prev


def fixed_tail(t: int, tail: int = TAIL0) -> int:
    return frame(t) ^ tail


def describe(k: int, **extra) -> dict:
    pub = compress_pubkey(scalar_mul(k)) if 0 < k < CURVE_N else None
    d = {
        "key_hex": f"{k:064x}",
        "bit_length": k.bit_length() if k else 0,
        "popcount": k.bit_count() if k else 0,
        "pubkey": pub,
        "valid_scalar": 0 < k < CURVE_N,
    }
    d.update(extra)
    return d


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--t-min", type=int, default=-4)
    ap.add_argument("--t-max", type=int, default=8)
    args = ap.parse_args()

    puzzles = list(load_puzzles())
    solved = {p.number: int(p.private_key, 16) for p in puzzles if p.private_key}
    by_key = {v: k for k, v in solved.items()}

    assert fixed_tail(0) == ORIG
    assert step(TAIL0, 0) == ORIG
    assert ORIG ^ frame(0) == TAIL0

    # --- fixed-tail family (diagram) + XOR deltas ---
    fixed_rows = []
    for t in range(args.t_min, args.t_max + 1):
        try:
            k = fixed_tail(t)
            fr = frame(t)
        except ValueError as exc:
            fixed_rows.append({"t": t, "error": str(exc)})
            continue
        delta = None
        if t > args.t_min:
            try:
                delta = f"{(fixed_tail(t - 1) ^ k):064x}"
            except ValueError:
                delta = None
        fixed_rows.append({
            "t": t,
            **describe(k, is_ORIG=k == ORIG, puzzle_match=by_key.get(k)),
            "frame_hex": f"{fr:064x}",
            "xor_delta_from_t_minus_1": delta,
        })

    # --- nested XOR chain: each prev becomes next XOR tail ---
    # Direction left of ORIG: t = -1, -2, ... starting prev=ORIG
    # Direction right of ORIG: t = 1, 2, ... starting prev=ORIG
    # Also seed chain from 0x31 at t=0.
    nested_left = [describe(ORIG, label="ORIG", t=0, prev_tail=hex(TAIL0))]
    k = ORIG
    for t in range(-1, args.t_min - 1, -1):
        try:
            fr = frame(t)
        except ValueError:
            break
        prev = k
        k = step(prev, t)
        nested_left.append(describe(
            k,
            label=f"xor_left[t={t}]",
            t=t,
            prev_hex=f"{prev:064x}",
            frame_hex=f"{fr:064x}",
            xor_delta=f"{(prev ^ k):064x}",  # == frame(t)
            peel_xor_recovers_prev=(k ^ fr) == prev,
            puzzle_match=by_key.get(k),
        ))
        if k.bit_length() > 256:
            break

    nested_right = [describe(ORIG, label="ORIG", t=0, prev_tail=hex(TAIL0))]
    k = ORIG
    for t in range(1, args.t_max + 1):
        try:
            fr = frame(t)
        except ValueError:
            break
        prev = k
        k = step(prev, t)
        nested_right.append(describe(
            k,
            label=f"xor_right[t={t}]",
            t=t,
            prev_hex=f"{prev:064x}",
            frame_hex=f"{fr:064x}",
            xor_delta=f"{(prev ^ k):064x}",
            peel_xor_recovers_prev=(k ^ fr) == prev,
            puzzle_match=by_key.get(k),
        ))

    # seed chain from 0x31 walking t=0,-1,-2,... with nested prev
    seed_chain = [describe(TAIL0, label="seed_0x31", t=None)]
    k = TAIL0
    for t in [0, -1, -2, -3, -4]:
        try:
            fr = frame(t)
        except ValueError:
            break
        prev = k
        k = step(prev, t)
        seed_chain.append(describe(
            k,
            label=f"from_seed[t={t}]",
            t=t,
            prev_hex=f"{prev:x}",
            frame_hex=f"{fr:064x}",
            is_ORIG=(k == ORIG),
            puzzle_match=by_key.get(k),
        ))

    # compare ADD nested vs XOR nested at t=-1
    msb, mid = 1 << 253, MID << 125
    add_nested = msb + mid + ORIG
    xor_nested = step(ORIG, -1)

    # BTC: does step(key(n-1), t) with some t match key(n)?
    # Natural t guess: align MSB of frame with puzzle bit length
    btc_xor_hits = []
    btc_add_hits = []
    for n in sorted(solved):
        if n - 1 not in solved:
            continue
        prev = solved[n - 1]
        # t such that msb = n-1 → 252-t = n-1 → t = 252-(n-1) = 253-n
        t = 253 - n
        try:
            pred_xor = step(prev, t)
        except ValueError:
            continue
        center = CENTER0 - t
        pred_add = (1 << (MSB0 - t)) + (MID << center) + prev
        if pred_xor == solved[n]:
            btc_xor_hits.append(n)
        if pred_add == solved[n]:
            btc_add_hits.append(n)

    # also try: next = prev XOR frame_only_mid_slide relative to prev.bit_length
    mid_only_hits = []
    for n in sorted(solved):
        if n - 1 not in solved:
            continue
        prev = solved[n - 1]
        msb_pos = n - 1
        center = msb_pos - 128
        fr = (1 << msb_pos) ^ ((MID << center) if center >= 0 else 0)
        if (prev ^ fr) == solved[n]:
            mid_only_hits.append(n)

    k_m1 = step(ORIG, -1)
    report = {
        "rule": "next(prev,t) = frame(t) XOR prev;  frame(t)=2^(252-t) XOR (0x38<<(124-t))",
        "orig_checks": {
            "frame(0)^0x31 == ORIG": fixed_tail(0) == ORIG,
            "ORIG^frame(0) == 0x31": (ORIG ^ frame(0)) == TAIL0,
        },
        "k_minus_1_with_prev_ORIG": describe(
            k_m1,
            t=-1,
            closed="frame(-1) XOR ORIG",
            frame_hex=f"{frame(-1):064x}",
            note="prev=ORIG is the new tail via XOR; not fixed 0x31",
        ),
        "vs_add_nested": {
            "xor": f"{xor_nested:064x}",
            "add": f"{add_nested:064x}",
            "same": xor_nested == add_nested,
            "xor_of_the_two": f"{(xor_nested ^ add_nested):064x}",
            "note": "overlap in mid bits: XOR clears carries that ADD would produce (0x48 vs 0xa8)",
        },
        "fixed_tail_family": fixed_rows,
        "nested_xor_left_from_ORIG": nested_left,
        "nested_xor_right_from_ORIG": nested_right,
        "seed_chain_0x31": seed_chain,
        "btc_hits": {
            "xor_step_aligned_msb": btc_xor_hits,
            "add_step_aligned_msb": btc_add_hits,
            "prev_xor_frame_at_n": mid_only_hits,
        },
    }

    out_j = Path("output/sparse_key_xor_tail.json")
    out_t = Path("output/sparse_key_xor_tail.txt")
    out_j.write_text(json.dumps(report, indent=2))

    lines = [
        "XOR + PREV-AS-TAIL",
        "  frame(t) = 2^(252-t) XOR (0x38 << (124-t))",
        "  next(prev, t) = frame(t) XOR prev",
        "",
        "ORIG = frame(0) XOR 0x31",
        f"peel: ORIG XOR frame(0) = {ORIG ^ frame(0):x}",
        "",
        "k=-1 with prev=ORIG (not fixed 0x31):",
        f"  frame(-1) = {frame(-1):064x}",
        f"  next       = {k_m1:064x}",
        f"  pub        = {compress_pubkey(scalar_mul(k_m1))}",
        f"  XOR delta  = frame(-1)  (prev XOR next)",
        "",
        "vs ADD nested:",
        f"  XOR {xor_nested:064x}",
        f"  ADD {add_nested:064x}",
        "",
        "=== fixed-tail family (prev=0x31) + sliding XOR delta ===",
    ]
    prev_k = None
    for r in fixed_rows:
        if "error" in r:
            continue
        mark = "  ← ORIG" if r.get("is_ORIG") else ""
        lines.append(f"  t={r['t']:3d}  {r['key_hex']}{mark}")
        if r.get("xor_delta_from_t_minus_1"):
            lines.append(f"       delta← = {r['xor_delta_from_t_minus_1']}")

    lines += ["", "=== nested XOR left (prev updates each step) ==="]
    for r in nested_left:
        lines.append(f"  t={str(r.get('t')):4s}  {r['key_hex']}  pop={r['popcount']}")
        if r.get("frame_hex"):
            lines.append(f"        frame/delta = {r['frame_hex']}")
        if r.get("pubkey"):
            lines.append(f"        pub = {r['pubkey']}")

    lines += [
        "",
        f"BTC XOR-step hits: {btc_xor_hits or 'none'}",
        f"BTC ADD-step hits: {btc_add_hits or 'none'}",
        f"BTC prev^frame hits: {mid_only_hits or 'none'}",
    ]
    out_t.write_text("\n".join(lines) + "\n")
    print(out_t.read_text())
    print(f"Wrote {out_j}")
    print(f"Wrote {out_t}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
