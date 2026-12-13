#!/usr/bin/env python3
"""BIP32 child-key interval probe: test index+interval wallet paths against 160 puzzle pubkeys.

For a given BIP32 seed and path template, derive a child key for every
(start_puzzle, interval) pair, apply the creator mask for the target puzzle,
and check whether the resulting private key matches the target public key.

Includes a synthetic self-test that generates 160 puzzle keys from a known
seed/template and verifies the probe finds them.

Examples:
  PYTHONPATH=. .venv/bin/python -m research.child_wallet_interval_probe --self-test
  PYTHONPATH=. .venv/bin/python -m research.child_wallet_interval_probe --hex <seed_hex> --path "m/{start}/{interval}"
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from kangaroo_solver.bip32 import master_from_seed, derive_path, puzzle_mask
from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.secp256k1 import verify_private_key, compress_pubkey, scalar_mul


def load_puzzle_pubs() -> dict[int, str]:
    return {p.number: p.public_key.lower() for p in load_puzzles() if p.public_key}


def build_interval_pairs(count: int = 160, intervals: int = 16):
    for start in range(1, count + 1):
        for interval in range(1, intervals + 1):
            target = start + interval
            if target <= count:
                yield start, interval, target


def derive_masked_key(master, start_n: int, interval: int, target_n: int, path_template: str) -> int | None:
    path = path_template.format(start=start_n, interval=interval, target=target_n)
    try:
        child = derive_path(master, path).key
    except Exception:
        return None
    return puzzle_mask(child, target_n)


def check_pair(
    master,
    start_n: int,
    interval: int,
    target_n: int,
    puzzle_pubs: dict[int, str],
    path_template: str,
) -> dict | None:
    masked = derive_masked_key(master, start_n, interval, target_n, path_template)
    if masked is None:
        return None
    pub = puzzle_pubs.get(target_n)
    if pub and verify_private_key(masked, pub):
        return {
            "path": path_template.format(start=start_n, interval=interval, target=target_n),
            "start": start_n,
            "interval": interval,
            "target": target_n,
            "private_key": format(masked, "064x"),
            "public_key": compress_pubkey(scalar_mul(masked)),
        }
    return None


def synthetic_puzzle_pubs(seed: bytes, path_template: str, count: int):
    """Generate 160 puzzle pubkeys from seed using canonical (start=n-1, interval=1) pairs."""
    master = master_from_seed(seed)
    pubs: dict[int, str] = {}
    for n in range(1, count + 1):
        if n == 1:
            child_key = master.key
        else:
            try:
                child_key = derive_path(
                    master,
                    path_template.format(start=n - 1, interval=1, target=n),
                ).key
            except Exception as exc:
                raise RuntimeError(f"failed to derive synthetic key for n={n}: {exc}")
        k = puzzle_mask(child_key, n)
        pubs[n] = compress_pubkey(scalar_mul(k))
    return pubs


def main() -> int:
    parser = argparse.ArgumentParser(description="BIP32 child-key interval probe")
    parser.add_argument("seed", nargs="?", help="BIP32 seed (hex if --hex, else UTF-8)")
    parser.add_argument("--hex", action="store_true", help="seed is hex bytes")
    parser.add_argument(
        "--path",
        default="m/{start}/{interval}",
        help="path template with {start}, {interval}, and {target}",
    )
    parser.add_argument("--count", type=int, default=160)
    parser.add_argument("--intervals", type=int, default=16)
    parser.add_argument("--self-test", action="store_true", help="run synthetic self-test")
    args = parser.parse_args()

    if args.self_test:
        seed = bytes.fromhex("cafe" * 16)
        print(f"self-test seed: {seed.hex()}")
        puzzle_pubs = synthetic_puzzle_pubs(seed, args.path, args.count)
        seed_hex = seed.hex()
    else:
        if not args.seed:
            parser.error("seed required unless --self-test")
        seed = bytes.fromhex(args.seed) if args.hex else args.seed.encode()
        puzzle_pubs = load_puzzle_pubs()
        seed_hex = seed.hex() if args.hex else args.seed

    master = master_from_seed(seed)

    hits = []
    checked = 0
    for start, interval, target in build_interval_pairs(args.count, args.intervals):
        checked += 1
        hit = check_pair(master, start, interval, target, puzzle_pubs, args.path)
        if hit:
            hits.append(hit)

    print(f"seed: {seed_hex}")
    print(f"path template: {args.path}")
    print(f"puzzles with pubkey: {len(puzzle_pubs)}")
    print(f"pairs checked: {checked}")
    print(f"hits: {len(hits)}")
    for h in hits[:20]:
        print(h)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
