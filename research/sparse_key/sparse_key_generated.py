#!/usr/bin/env python3
"""
Sparse / puzzle key chain — tail is ALWAYS the previous key (never fixed 0x31).

Rule
----
  next(prev, n) = 2^(n-1)  +  mid(n)  +  prev

  mid(n) = 0x38 · 2^(n-1-128)   if n-1 >= 128 else 0

- `prev` = the previous key (full value), not a constant.
- 0x31 appears only when the previous key *is* 0x31 (e.g. peel ORIG → #6).
- Forward bit-op view: new MSB + optional center block; low bits = previous key.

Reproduce known: for each solved puzzle n>1 with n-1 solved, check formula.
Generate unknown: for each unsolved n whose n-1 is known, emit next(key(n-1), n).

Sparse ORIG is the special case:
  ORIG = next(0x31, 253-bit msb@252) = 2^252 + 0x38·2^124 + key#6
  next_after_ORIG = next(ORIG, msb@253) = 2^253 + 0x38·2^125 + ORIG
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles
from kangaroo_solver.secp256k1 import N as CURVE_N, compress_pubkey, scalar_mul, verify_private_key

_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def priv_to_p2pkh(priv: int) -> str | None:
    """Compressed P2PKH address for a private key (puzzle targets use this)."""
    if not (0 < priv < CURVE_N):
        return None
    pub = compress_pubkey(scalar_mul(priv))
    h160 = hashlib.new("ripemd160", hashlib.sha256(bytes.fromhex(pub)).digest()).digest()
    payload = b"\x00" + h160
    chk = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    data = payload + chk
    n = int.from_bytes(data, "big")
    out = ""
    while n:
        n, r = divmod(n, 58)
        out = _B58[r] + out
    pad = 0
    for b in data:
        if b == 0:
            pad += 1
        else:
            break
    return ("1" * pad) + out

ORIG_HEX = "1000000000000000000000000000000380000000000000000000000000000031"
ORIG = int(ORIG_HEX, 16)
MID = 0x38
GAP = 128


def mid_block(msb_pos: int) -> int:
    """Center marker 0x38 placed GAP bits below MSB (0 if it would go negative)."""
    center = msb_pos - GAP
    if center < 0:
        return 0
    return MID << center


def next_key(prev: int, *, msb_pos: int) -> int:
    """
    One step forward: MSB + center + previous key as tail.

    msb_pos = bit index of new MSB (for puzzle n, msb_pos = n-1).
    """
    return (1 << msb_pos) + mid_block(msb_pos) + prev


def next_puzzle(prev: int, n: int) -> int:
    """Predict puzzle #n private key from previous key."""
    return next_key(prev, msb_pos=n - 1)


def prev_key(k: int) -> int:
    """Reverse: peel MSB + center → recover previous tail key."""
    msb_pos = k.bit_length() - 1
    return k - (1 << msb_pos) - mid_block(msb_pos)


def describe(k: int, **extra) -> dict:
    d = {
        "key_hex": f"{k:064x}",
        "bit_length": k.bit_length(),
        "popcount": k.bit_count(),
        "pubkey": compress_pubkey(scalar_mul(k)) if 0 < k < CURVE_N else None,
        "valid_scalar": 0 < k < CURVE_N,
    }
    d.update(extra)
    return d


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    puzzles = list(load_puzzles())
    solved = {p.number: int(p.private_key, 16) for p in puzzles if p.private_key}

    # --- verify ORIG = next(0x31) with msb@252 ---
    assert next_key(0x31, msb_pos=252) == ORIG
    assert prev_key(ORIG) == 0x31 == solved[6]

    # --- reproduce known consecutive puzzles ---
    reproduced = []
    missed = []
    for n in sorted(solved):
        if n - 1 not in solved:
            continue
        pred = next_puzzle(solved[n - 1], n)
        ok = pred == solved[n]
        row = {
            "puzzle": n,
            "prev_puzzle": n - 1,
            "match": ok,
            "predicted": f"{pred:064x}",
            "actual": f"{solved[n]:064x}",
        }
        (reproduced if ok else missed).append(row)

    # --- generate unknowns: unsolved n with known n-1 ---
    # These puzzles publish an address but usually NO pubkey, so the real
    # check is derived P2PKH vs target address (not pub_match).
    generated = []
    addr_hits = 0
    for p in puzzles:
        n = p.number
        if p.private_key or n - 1 not in solved:
            continue
        prev = solved[n - 1]
        pred = next_puzzle(prev, n)
        in_range = p.range_min <= pred <= p.range_max
        pub_match = None
        if p.public_key and 0 < pred < CURVE_N:
            pub_match = verify_private_key(pred, p.public_key)
        derived_addr = priv_to_p2pkh(pred)
        addr_match = bool(p.address) and derived_addr == p.address
        if addr_match:
            addr_hits += 1
        generated.append({
            "puzzle": n,
            "from_prev": n - 1,
            "formula": f"2^{n-1} + mid({n}) + key({n-1})",
            "mid": hex(mid_block(n - 1)),
            "prev_key": f"{prev:064x}",
            **describe(pred),
            "in_range": in_range,
            "pubkey_match": pub_match,
            "derived_address": derived_addr,
            "target_address": p.address,
            "address_match": addr_match,
            "target_pubkey": p.public_key or None,
            "note": (
                "in_range only means MSB+prev sits in [2^(n-1), 2^n); "
                "address_match is the correctness check (these gaps have no pubkey)."
            ),
        })

    # --- sparse unknowns after ORIG (prev = ORIG, not 0x31) ---
    sparse_next = next_key(ORIG, msb_pos=253)
    sparse_chain = [describe(ORIG, label="ORIG", prev_tail="key#6=0x31")]
    k = ORIG
    for i in range(1, 6):
        msb = k.bit_length()  # new MSB one above current
        k = next_key(k, msb_pos=msb)
        sparse_chain.append(describe(
            k,
            label=f"sparse +{i}",
            prev_tail="full previous key",
            msb_pos=msb,
        ))
        if k.bit_length() > 256:
            break

    report = {
        "rule": "next(prev,n) = 2^(n-1) + mid(n) + prev   # prev = previous key, NEVER a fixed constant",
        "mid": "0x38 << (n-1-128) when n>128, else 0",
        "orig_check": {
            "ORIG == next(0x31, msb=252)": next_key(0x31, msb_pos=252) == ORIG,
            "prev_key(ORIG) == BTC#6": prev_key(ORIG) == solved[6],
        },
        "reproduce_known_consecutive": {
            "matched": len(reproduced),
            "missed": len(missed),
            "matched_puzzles": [r["puzzle"] for r in reproduced],
            "note": "Only early puzzles match exactly; formula still used to GENERATE unknowns from last known prev",
        },
        "generated_unknown_puzzles": generated,
        "address_verification": {
            "derived_address_matches_target": addr_hits,
            "total_generated": len(generated),
            "verdict": (
                "NONE of the generated candidates produce the puzzle address. "
                "They look 'close' because 2^(n-1)+key(n-1) is always in-range and "
                "reuses the previous key's low bits, but on known consecutive puzzles "
                "the same formula only matches #2 and #3 — error is ~n bits, so the "
                "address (hash of pubkey) cannot match."
            ),
        },
        "sparse_after_ORIG": {
            "note": "tail = ORIG (previous key), not 0x31",
            "next": describe(sparse_next, label="next_after_ORIG", prev_tail="ORIG"),
            "chain": sparse_chain,
        },
    }

    out = Path("output/sparse_key_generated.json")
    out.write_text(json.dumps(report, indent=2))

    lines = [
        "TAIL = PREVIOUS KEY (not fixed 0x31)",
        "",
        "next(prev, n) = 2^(n-1) + mid(n) + prev",
        "",
        f"Known consecutive exact matches: {len(reproduced)}/{len(reproduced)+len(missed)} → {[r['puzzle'] for r in reproduced]}",
        "",
        f"ADDRESS CHECK: {addr_hits}/{len(generated)} generated keys match target address",
        "  (in_range=True is NOT a solve — only address/pubkey match is)",
        "",
        f"=== GENERATED UNKNOWN PUZZLES ({len(generated)}) from previous key ===",
    ]
    for g in generated:
        lines.append(
            f"  #{g['puzzle']:3d} ← #{g['from_prev']}  mid={g['mid']}  "
            f"in_range={g['in_range']}  addr_match={g['address_match']}"
        )
        lines.append(f"       key={g['key_hex']}")
        if g["pubkey"]:
            lines.append(f"       pub={g['pubkey']}")
        lines.append(f"       derived_addr={g['derived_address']}")
        lines.append(f"       target_addr ={g['target_address']}")

    lines += [
        "",
        "=== SPARSE after ORIG (prev=ORIG) ===",
        f"  {sparse_next:064x}",
        f"  pub={compress_pubkey(scalar_mul(sparse_next))}",
    ]
    Path("output/sparse_key_generated.txt").write_text("\n".join(lines) + "\n")

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("Rule: next = 2^(n-1) + mid(n) + PREVIOUS KEY")
        print("      (0x31 only when previous key is actually 0x31)")
        print()
        print(f"  ORIG = next(key#6) ✓   prev(ORIG) = #6 ✓")
        print(f"  Known consecutive exact fits: {len(reproduced)}/{len(reproduced)+len(missed)}")
        print()
        print(f"  Generated {len(generated)} candidates; address matches: {addr_hits}/{len(generated)}")
        for g in generated[:4]:
            print(f"    #{g['puzzle']}: addr_match={g['address_match']}")
            print(f"      derived={g['derived_address']}")
            print(f"      target ={g['target_address']}")
        if len(generated) > 4:
            print(f"    ... {len(generated)-4} more (all addr_match=False)")
        print()
        print("  Sparse next (prev=ORIG, not 0x31):")
        print(f"    {sparse_next:064x}")
        print(f"    pub={compress_pubkey(scalar_mul(sparse_next))}")
        print(f"\nWrote {out}")
        print("Wrote output/sparse_key_generated.txt")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
