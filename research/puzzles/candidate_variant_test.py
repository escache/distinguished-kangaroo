#!/usr/bin/env python3
"""Bounded structural variants of a Puzzle #71 candidate anchor."""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from collections import Counter
from pathlib import Path

from kangaroo_solver.bit_flip_hunt import check_target, hash160_from_priv
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.secp256k1 import G, compress_pubkey, point_add, scalar_mul

ROOT = Path(__file__).resolve().parents[2]
LOW = 1 << 70
HIGH = (1 << 71) - 1
VISIBLE_MASK = (1 << 70) - 1


def normalize(raw: int) -> int:
    return LOW | (raw & VISIBLE_MASK)


def reverse_bits(value: int, width: int) -> int:
    return int(f"{value:0{width}b}"[::-1], 2)


def inverse_gray(value: int) -> int:
    result = 0
    while value:
        result ^= value
        value >>= 1
    return result


def rotl(value: int, shift: int, width: int = 70) -> int:
    mask = (1 << width) - 1
    shift %= width
    value &= mask
    return ((value << shift) | (value >> (width - shift))) & mask


def structured_variants(anchor: int) -> dict[int, set[str]]:
    variants: dict[int, set[str]] = {}

    def add(raw: int, family: str) -> None:
        candidate = normalize(raw)
        if LOW <= candidate <= HIGH:
            variants.setdefault(candidate, set()).add(family)

    residual = anchor & VISIBLE_MASK
    add(anchor, "identity")
    add(~residual, "complement")
    add(residual ^ (residual >> 1), "gray")
    add(inverse_gray(residual), "inverse-gray")
    add(reverse_bits(residual, 70), "reverse-70-bits")
    add(reverse_bits(anchor, 71), "reverse-71-bits")

    nine = anchor.to_bytes(9, "big")
    add(int.from_bytes(nine[::-1], "big"), "reverse-9-bytes")
    add(int.from_bytes(anchor.to_bytes(32, "big")[::-1], "big"), "reverse-32-bytes")
    hex18 = f"{anchor:018x}"
    add(int(hex18[::-1], 16), "reverse-nibbles")

    for shift in range(1, 70):
        add(rotl(residual, shift), "rotate-visible")
        add(rotl(residual, -shift), "rotate-visible")
    for bit in range(71):
        add(anchor ^ (1 << bit), "one-bit-flip")
    for left in range(71):
        for right in range(left + 1, 71):
            add(anchor ^ (1 << left) ^ (1 << right), "two-bit-flip")

    for position in range(9):
        shift = 8 * position
        cleared = anchor & ~(0xFF << shift)
        for byte in range(256):
            add(cleared | (byte << shift), "byte-substitution")
    for position in range(18):
        shift = 4 * position
        cleared = anchor & ~(0xF << shift)
        for nibble in range(16):
            add(cleared | (nibble << shift), "nibble-substitution")

    constants = (1, 2, 3, 5, 7, 17, 31, 127, 255, 256, 257, 0x9E3779B9,
                 0xDEADBEEF, 0xBF58476D1CE4E5B9)
    for constant in constants:
        add(anchor + constant, "add-constant")
        add(anchor - constant, "subtract-constant")
        add(anchor ^ constant, "xor-constant")
        add(anchor * constant, "multiply-constant")

    payloads = (anchor.to_bytes(9, "big"), anchor.to_bytes(32, "big"),
                str(anchor).encode(), f"{anchor:x}".encode(), f"{anchor:018x}".encode())
    for payload in payloads:
        sha = hashlib.sha256(payload).digest()
        add(int.from_bytes(sha, "big"), "sha256")
        add(int.from_bytes(sha, "little"), "sha256-little")
        add(int.from_bytes(hashlib.sha256(sha).digest(), "big"), "double-sha256")
    return variants


def compressed_hash160(point: tuple[int, int]) -> bytes:
    public_key = bytes.fromhex(compress_pubkey(point))
    return hashlib.new("ripemd160", hashlib.sha256(public_key).digest()).digest()


def scan(anchor: int, radius: int) -> dict:
    target = get_puzzle(71)
    if target is None:
        raise RuntimeError("Puzzle #71 is missing")
    target_hash = bytes.fromhex(target.hash160)
    started = time.time()
    variants = structured_variants(anchor)
    family_counts = Counter(family for families in variants.values() for family in families)
    hits: list[dict] = []
    for candidate, families in variants.items():
        if check_target(candidate, target_hash):
            hits.append({"key": hex(candidate), "families": sorted(families)})

    local_low = max(LOW, anchor - radius)
    local_high = min(HIGH, anchor + radius)
    point = scalar_mul(local_low, G)
    if point is None:
        raise AssertionError("invalid local starting point")
    local_checked = 0
    for candidate in range(local_low, local_high + 1):
        if compressed_hash160(point) == target_hash:
            hits.append({"key": hex(candidate), "families": ["local-neighborhood"]})
            break
        local_checked += 1
        if candidate != local_high:
            next_point = point_add(point, G)
            if next_point is None:
                raise AssertionError("unexpected point at infinity")
            point = next_point

    return {
        "schema_version": 1,
        "anchor": hex(anchor),
        "puzzle": 71,
        "range": [hex(LOW), hex(HIGH)],
        "target_hash160": target.hash160,
        "structured_unique_candidates": len(variants),
        "structured_family_counts_before_cross_family_dedup": dict(sorted(family_counts.items())),
        "local_radius": radius,
        "local_interval": [hex(local_low), hex(local_high)],
        "local_checked": local_checked,
        "total_verifications": len(variants) + local_checked,
        "hits": hits,
        "runtime_seconds": time.time() - started,
        "non_claims": [
            "No hit rejects only the enumerated transformations and local interval.",
            "The score 21.8 from the source chat was not used because it was self-referential.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--anchor", type=lambda value: int(value, 0), default=0x67B89068F23FD3B9B8)
    parser.add_argument("--radius", type=int, default=1 << 15)
    parser.add_argument("--json", type=Path, default=ROOT / "output" / "candidate_67b890_variants.json")
    args = parser.parse_args()
    report = scan(args.anchor, args.radius)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"structured={report['structured_unique_candidates']:,}")
    print(f"local={report['local_checked']:,}")
    print(f"total={report['total_verifications']:,}")
    print(f"hits={len(report['hits'])}")
    print(f"runtime={report['runtime_seconds']:.3f}s")
    print(f"report={args.json}")
    return 0 if report["hits"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
