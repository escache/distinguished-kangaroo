#!/usr/bin/env python3
"""
Cheap shift-window hunts from tier/bit-shift hypotheses:

  1. dist32 ± delta shell around k29 (delta = dist32 - k29, ~25-bit band)
  2. rest106 Hamming ball (≤ max_weight flips) around k105 low 106b → (dist32<<106)|rest
  3. TRAILING_138 ± gap (literal ±8 and ±255)

Targets: Block 1 w, Aranyn signer d, puzzle #135 pubkey.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from itertools import combinations
from pathlib import Path

from kangaroo_solver.block1 import (
    PUBLIC_KEY_COMPRESSED,
    SIGNER_PUBLIC_KEY,
    TRAILING_138,
    recover_signer_private_key,
)
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.reduction import DIST32, REST106
from kangaroo_solver.secp256k1 import G, N, compress_pubkey, point_add, scalar_mul, verify_private_key

OUT_JSON = Path("output/shift_window_hunt.json")


def hamming_ball(center: int, nbits: int, max_weight: int, limit: int):
    """Yield nbits-wide integers within Hamming distance max_weight of center."""
    yielded = 0
    yield center
    yielded += 1
    if yielded >= limit:
        return
    for w in range(1, max_weight + 1):
        for positions in combinations(range(nbits), w):
            v = center ^ sum(1 << p for p in positions)
            yield v
            yielded += 1
            if yielded >= limit:
                return


_P135_PUB: str | None = None


def _targets() -> list[tuple[str, str]]:
    global _P135_PUB
    if _P135_PUB is None:
        _P135_PUB = get_puzzle(135).public_key
    return [
        ("block1_w", PUBLIC_KEY_COMPRESSED),
        ("signer_d", SIGNER_PUBLIC_KEY),
        ("puzzle135", _P135_PUB),
    ]


def check_targets(k: int, label: str, pt: tuple[int, int] | None = None) -> list[dict]:
    if k <= 0 or k >= N:
        return []
    if pt is None:
        pt = scalar_mul(k, G)
    if pt is None:
        return []
    comp = compress_pubkey(pt)
    hits: list[dict] = []
    for name, pub in _targets():
        if pub and comp.lower() == pub.lower():
            hits.append({"target": name, "key_hex": hex(k), "label": label})
    return hits


def scan_int_range(lo: int, hi: int, label: str) -> list[dict]:
    """Linear scan with incremental EC (pubkey-known verify)."""
    width = hi - lo + 1
    bits = max(0, width.bit_length() - 1)
    print(f"\n[{label}] ~2^{bits} keys  lo={lo:#x} hi={hi:#x}", flush=True)
    t0 = time.time()
    hits: list[dict] = []

    pos = scalar_mul(lo, G)
    if pos is None:
        print("  degenerate start", flush=True)
        return hits

    hits.extend(check_targets(lo, label, pos))
    if hits:
        return hits

    step = scalar_mul(1, G)
    report = max(1, width // 20)
    for i in range(1, width):
        pos = point_add(pos, step)
        if pos is None:
            continue
        k = lo + i
        hits.extend(check_targets(k, label, pos))
        if hits:
            print(f"  HIT at offset {i} ({time.time() - t0:.1f}s)", flush=True)
            return hits
        if i % report == 0:
            rate = i / max(time.time() - t0, 1e-9)
            print(f"  ... {i:,}/{width:,} ({100 * i / width:.0f}%) {rate:,.0f} keys/s", flush=True)

    elapsed = time.time() - t0
    print(f"  miss ({elapsed:.1f}s, {width / max(elapsed, 1e-9):,.0f} keys/s)", flush=True)
    return hits


def hunt_dist32_shell(k29: int, delta: int) -> list[dict]:
    """Band around k29 and dist32 separated by delta."""
    lo = min(k29, DIST32) - delta
    hi = max(k29, DIST32) + delta
    lo = max(1, lo)
    hi = min(N - 1, hi)
    return scan_int_range(lo, hi, f"dist32_shell_delta_{delta:#x}")


def hunt_rest106_hamming(k105_lo106: int, max_weight: int, limit: int) -> list[dict]:
    """(dist32<<106)|rest for rest in Hamming ball around k105 low 106b."""
    print(
        f"\n[rest106_hamming] center=k105_lo106 weight≤{max_weight} limit={limit:,}",
        flush=True,
    )
    t0 = time.time()
    hits: list[dict] = []
    checked = 0
    mask106 = (1 << 106) - 1

    for rest in hamming_ball(k105_lo106 & mask106, 106, max_weight, limit):
        k = (DIST32 << 106) | (rest & mask106)
        if k <= 0 or k >= N:
            continue
        checked += 1
        pt = scalar_mul(k, G)
        hits.extend(check_targets(k, f"rest_hamming_w{max_weight}", pt))
        if hits:
            print(f"  HIT after {checked:,} ({time.time() - t0:.1f}s)", flush=True)
            return hits
        if checked % 100_000 == 0:
            rate = checked / max(time.time() - t0, 1e-9)
            print(f"  ... {checked:,} ({rate:,.0f}/s)", flush=True)

    # Also try ball around REST106 itself (binary suffix, not k105)
    for rest in hamming_ball(REST106, 106, min(3, max_weight), min(limit // 4, 250_000)):
        k = (DIST32 << 106) | rest
        checked += 1
        pt = scalar_mul(k, G)
        hits.extend(check_targets(k, "rest_hamming_REST106_center", pt))
        if hits:
            return hits

    elapsed = time.time() - t0
    print(f"  miss ({checked:,} candidates, {elapsed:.1f}s)", flush=True)
    return hits


def hunt_trailing_gap(gap_small: int, gap_wide: int) -> list[dict]:
    hits: list[dict] = []
    for radius, name in [(gap_small, "trailing_pm8"), (gap_wide, "trailing_pm255")]:
        lo = max(1, TRAILING_138 - radius)
        hi = min(N - 1, TRAILING_138 + radius)
        hits.extend(scan_int_range(lo, hi, name))
        if hits:
            return hits
    return hits


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--hunt", choices=("all", "dist32", "hamming", "trailing"), default="all")
    ap.add_argument("--hamming-weight", type=int, default=4, help="Max bit flips (106b)")
    ap.add_argument("--hamming-limit", type=int, default=1 << 20, help="Cap Hamming candidates")
    ap.add_argument("--skip-dist32", action="store_true", help="Skip ~67M-key dist32 shell")
    args = ap.parse_args()

    solved = get_puzzle(29)
    if not solved.private_key:
        print("puzzle #29 key missing", file=sys.stderr)
        return 1
    k29 = int(solved.private_key, 16)
    k105 = get_puzzle(105)
    k105_lo106 = int(k105.private_key, 16) & ((1 << 106) - 1) if k105.private_key else 0
    delta = DIST32 - k29

    print("=== Shift-window hunt ===", flush=True)
    print(f"dist32={DIST32:#x} k29={k29:#x} delta={delta:#x} ({delta.bit_length()}b)", flush=True)
    print(f"REST106={REST106:#x} k105_lo106={k105_lo106:#x}", flush=True)
    print(f"TRAILING={TRAILING_138:#x}", flush=True)

    all_hits: list[dict] = []
    t0 = time.time()

    if args.hunt in ("all", "dist32") and not args.skip_dist32:
        all_hits.extend(hunt_dist32_shell(k29, delta))

    if args.hunt in ("all", "hamming") and not all_hits:
        all_hits.extend(hunt_rest106_hamming(k105_lo106, args.hamming_weight, args.hamming_limit))

    if args.hunt in ("all", "trailing") and not all_hits:
        all_hits.extend(hunt_trailing_gap(8, 255))

    report = {
        "dist32": hex(DIST32),
        "k29": hex(k29),
        "delta": hex(delta),
        "hits": all_hits,
        "elapsed_s": round(time.time() - t0, 2),
        "verdict": "SOLVED" if all_hits else "miss",
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2))

    if all_hits:
        for h in all_hits:
            print(f"\n*** SOLVED {h['target']} *** {h['key_hex']} ({h['label']})", flush=True)
        if any(h["target"] == "block1_w" for h in all_hits):
            w = int(all_hits[0]["key_hex"], 16)
            d = recover_signer_private_key(w)
            sol = Path("output/solution_block1_shift.txt")
            sol.write_text(f"wallet_private_key={w:064x}\nsigner_private_key={d:064x}\n")
            print(f"Saved {sol}", flush=True)
        print(f"\nReport: {OUT_JSON}", flush=True)
        return 0

    print(f"\nNo hits. Report: {OUT_JSON}", flush=True)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
