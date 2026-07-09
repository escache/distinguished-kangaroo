#!/usr/bin/env python3
"""
Recover signer d from the user ECDSA signature once nonce k (Puzzle #160) is known.

  k·G = R = 02e0a8b039…  (Puzzle #160)
  d·G = P = 035bc34b30…  (signer)
  k ≡ A + B·d (mod n)

Usage:
  python3 solve_user_signature.py kangaroo [--max-steps N] [--seed S]
  python3 solve_user_signature.py recover --k HEX
  python3 solve_user_signature.py export-kangaroo -o output/puzzle160_kangaroo.txt
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from kangaroo_solver.export import export_kangaroo_config
from kangaroo_solver.kangaroo import pollard_kangaroo, recommended_steps
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.secp256k1 import N, compress_pubkey, verify_private_key

MSG = b"What is the nonce value of this message representing?"
Z = int.from_bytes(hashlib.sha256(MSG).digest(), "big")
R = 0xE0A8B039282FAF6FE0FD769CFBC4B6B4CF8758BA68220EAC420E32B91DDFA673
S = 0x14B9D3E76C5B1629ECF97FFF95D7A4BBDAC87CC26099ADA28066C6FF1EB91913
SIGNER_PUB = "035bc34b30e08926f04d1c766401a5b6842574e306c7b7224ff0ac6f82e550f493"
NONCE_PUB = "02e0a8b039282faf6fe0fd769cfbc4b6b4cf8758ba68220eac420e32b91ddfa673"

A = (Z * pow(S, -1, N)) % N
B = (R * pow(S, -1, N)) % N
BINV = pow(B, -1, N)


def recover_d_from_k(k: int) -> int:
    return ((k - A) * BINV) % N


def recover_k_from_d(d: int) -> int:
    return (A + B * d) % N


def verify_solution(k: int, d: int) -> dict:
    ok_k = verify_private_key(k, NONCE_PUB)
    ok_d = verify_private_key(d, SIGNER_PUB)
    ok_lin = (A + B * d) % N == k % N
    return {"k_verifies_R": ok_k, "d_verifies_P": ok_d, "linear_ok": ok_lin, "all_ok": ok_k and ok_d and ok_lin}


def cmd_recover(args: argparse.Namespace) -> int:
    k = int(args.k, 16)
    d = recover_d_from_k(k)
    report = {
        "k": hex(k),
        "d": hex(d),
        "signer_pubkey": SIGNER_PUB,
        "nonce_pubkey": NONCE_PUB,
        **verify_solution(k, d),
    }
    out = Path(args.output) if args.output else None
    text = json.dumps(report, indent=2)
    print(text)
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n")
        print(f"Wrote {out}")
    return 0 if report["all_ok"] else 1


def cmd_kangaroo(args: argparse.Namespace) -> int:
    target = get_puzzle(160, path="solver_data/puzzle_targets.csv")
    if target is None:
        raise SystemExit("Puzzle #160 not in solver_data/puzzle_targets.csv")
    steps = args.max_steps or recommended_steps(target.range_min, target.range_max)
    print(f"Puzzle #160 kangaroo: range [{target.range_min:x}, {target.range_max:x}]")
    print(f"Target pubkey: {target.public_key}")
    print(f"Recommended steps ~{recommended_steps(target.range_min, target.range_max):,}; running {steps:,}")
    print("NOTE: ~2^80 group ops required for full interval — CPU will not finish quickly.")

    result = pollard_kangaroo(
        target.public_key,
        target.range_min,
        target.range_max,
        max_wild_steps=steps,
        seed=args.seed,
    )
    if result is None:
        print("No key found in allotted steps.")
        return 1

    k = result.private_key
    d = recover_d_from_k(k)
    report = {
        "kangaroo": {
            "private_key": hex(k),
            "range_min": hex(result.range_min),
            "range_max": hex(result.range_max),
            "wild_hops": result.wild_hops,
            "dp_bits": result.dp_bits,
        },
        "d": hex(d),
        **verify_solution(k, d),
    }
    print(json.dumps(report, indent=2))
    return 0 if report["all_ok"] else 1


def cmd_export(args: argparse.Namespace) -> int:
    target = get_puzzle(160, path="solver_data/puzzle_targets.csv")
    if target is None:
        raise SystemExit("Puzzle #160 not in solver_data/puzzle_targets.csv")
    path = export_kangaroo_config(target, args.output)
    print(f"JeanLucPons/Kangaroo config: {path}")
    print(path.read_text())
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="Solve user signature via Puzzle #160 nonce")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("recover", help="Given nonce k, compute signer d")
    r.add_argument("--k", required=True, help="nonce scalar hex")
    r.add_argument("-o", "--output", help="write JSON report")
    r.set_defaults(func=cmd_recover)

    k = sub.add_parser("kangaroo", help="CPU Pollard kangaroo on Puzzle #160")
    k.add_argument("--max-steps", type=int, help="wild kangaroo hop limit")
    k.add_argument("--seed", type=int, default=0)
    k.set_defaults(func=cmd_kangaroo)

    e = sub.add_parser("export-kangaroo", help="Export GPU kangaroo config")
    e.add_argument("-o", "--output", default="output/puzzle160_kangaroo.txt")
    e.set_defaults(func=cmd_export)

    return args.func(args) if (args := p.parse_args()).func else 1


if __name__ == "__main__":
    raise SystemExit(main())
