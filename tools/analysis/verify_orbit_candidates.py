#!/usr/bin/env python3
"""Verify orbit/synthesis candidate JSON against puzzle #71."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

from kangaroo_solver.ctheory import decompose_level1, decompose_level2, fused_r2
from kangaroo_solver.puzzle_db import get_puzzle

TARGET = "1PWo3JeB9jrGwfHDNpdGK54CRas7fsVzXU"


def priv_to_address(priv: int) -> str:
    from kangaroo_solver.secp256k1 import compress_pubkey, scalar_mul

    pt = scalar_mul(priv)
    if pt is None:
        return ""
    pub = compress_pubkey(pt)
    h160 = hashlib.new("ripemd160", hashlib.sha256(bytes.fromhex(pub)).digest()).digest()
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    v = b"\x00" + h160
    chk = hashlib.sha256(hashlib.sha256(v).digest()).digest()[:4]
    data = v + chk
    n = int.from_bytes(data, "big")
    res = ""
    while n > 0:
        n, r = divmod(n, 58)
        res = alphabet[r] + res
    pad = 0
    for b in data:
        if b == 0:
            pad += 1
        else:
            break
    return alphabet[0] * pad + res


def verify_candidates(cands: list[dict], *, puzzle_n: int = 71) -> dict:
    p = get_puzzle(puzzle_n)
    if not p:
        raise SystemExit(f"puzzle #{puzzle_n} not found")

    lo, hi = p.range_min, p.range_max
    rows = []
    hits = 0
    in_range = 0

    for c in cands:
        seed = int(c["seed"], 16)
        addr = priv_to_address(seed)
        ok_range = lo <= seed <= hi
        ok_addr = addr == (p.address or TARGET)
        if ok_range:
            in_range += 1
        if ok_addr:
            hits += 1

        r1, c1, d1 = decompose_level1(seed)
        r2, c2_true, d2 = decompose_level2(r1)
        d1_ratio = d1 / (r1 * r1) if r1 else 0.0

        rows.append({
            "seed": c["seed"],
            "bits": seed.bit_length(),
            "in_range": ok_range,
            "address_match": ok_addr,
            "address": addr,
            "score": c.get("score"),
            "orbit": c.get("orbit"),
            "nsteps": c.get("nsteps_used"),
            "user_r2": c.get("r2"),
            "user_c2": c.get("c2"),
            "d1_ratio": round(d1_ratio, 6),
            "r2_ratio_err": round(abs((c.get("r2") or 0) - d1_ratio), 4) if c.get("r2") else None,
            "ctheory_r2": r2,
            "ctheory_c2": c2_true,
            "fused_r2_near": abs(r2 - int(fused_r2(puzzle_n))) <= int(fused_r2(puzzle_n)) * 0.05,
        })

    return {
        "puzzle": puzzle_n,
        "target": p.address or TARGET,
        "count": len(cands),
        "in_range": in_range,
        "address_hits": hits,
        "score_9": sum(1 for r in rows if r["score"] == 9),
        "score_8": sum(1 for r in rows if r["score"] == 8),
        "bits_min": min(r["bits"] for r in rows) if rows else 0,
        "bits_max": max(r["bits"] for r in rows) if rows else 0,
        "r2_matches_d1_ratio": sum(1 for r in rows if r["r2_ratio_err"] is not None and r["r2_ratio_err"] < 0.05),
        "rows": rows,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("json_file", nargs="?", type=Path, help="JSON array file; else stdin")
    ap.add_argument("--puzzle", type=int, default=71)
    ap.add_argument("-o", type=Path, default=Path("output/orbit_candidates_report.json"))
    args = ap.parse_args()

    if args.json_file:
        data = json.loads(args.json_file.read_text())
    else:
        data = json.load(sys.stdin)

    report = verify_candidates(data, puzzle_n=args.puzzle)
    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(json.dumps(report, indent=2))

    print(f"Puzzle #{report['puzzle']} target: {report['target']}")
    print(f"Candidates: {report['count']}")
    print(f"In range [{report['bits_min']}-{report['bits_max']} bits]: {report['in_range']}/{report['count']}")
    print(f"Address hits: {report['address_hits']}")
    print(f"Score 9: {report['score_9']}  Score 8: {report['score_8']}")
    print(f"user r2 ≈ D1/R1² (±0.05): {report['r2_matches_d1_ratio']}/{report['count']}")
    print(f"Report: {args.o}")
    return 0 if report["address_hits"] == 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
