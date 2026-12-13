#!/usr/bin/env python3
"""Generate deterministic, synthetic secp256k1 benchmark targets.

The output is intentionally restricted to a small scalar interval so a
Pollard-kangaroo implementation can be validated against known answers.  It
does not derive addresses, query a network, or consume wallet material.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from cryptography.hazmat.primitives.asymmetric import ec


def compressed_pubkey(scalar: int) -> str:
    point = ec.derive_private_key(scalar, ec.SECP256K1()).public_key().public_numbers()
    prefix = 2 if point.y % 2 == 0 else 3
    return f"{prefix:02x}{point.x:064x}"


def deterministic_scalar(seed: bytes, index: int, lower: int, width: int) -> int:
    digest = hashlib.sha256(seed + index.to_bytes(8, "big")).digest()
    return lower + (int.from_bytes(digest, "big") % width)


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a synthetic low-entropy ECDLP corpus")
    parser.add_argument("--bits", type=int, default=28, help="interval width in bits (default: 28)")
    parser.add_argument("--count", type=int, default=128, help="number of unique targets (default: 128)")
    parser.add_argument("--seed", default="dk-research-benchmark-v1", help="public deterministic seed label")
    parser.add_argument("--output", type=Path, default=Path("output/low_entropy_28bit_corpus.jsonl"))
    args = parser.parse_args()
    if not 8 <= args.bits <= 48:
        parser.error("--bits must be between 8 and 48 for a practical benchmark")
    width = 1 << args.bits
    if not 1 <= args.count <= width:
        parser.error("--count must be positive and not exceed interval size")

    # [2^(bits-1), 2^bits) keeps every scalar in the advertised bit range.
    lower = 1 << (args.bits - 1)
    seed = args.seed.encode("utf-8")
    seen: set[int] = set()
    rows = []
    nonce = 0
    while len(rows) < args.count:
        scalar = deterministic_scalar(seed, nonce, lower, width // 2)
        nonce += 1
        if scalar in seen:
            continue
        seen.add(scalar)
        rows.append(
            {
                "id": f"synthetic-{len(rows) + 1:04d}",
                "private_scalar_hex": f"{scalar:064x}",
                "public_key_compressed_hex": compressed_pubkey(scalar),
            }
        )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    metadata = {
        "kind": "synthetic_low_entropy_secp256k1_benchmark",
        "warning": "Known private scalars for offline algorithm validation only; not wallet material.",
        "scalar_interval_inclusive": [f"0x{lower:x}", f"0x{lower + width // 2 - 1:x}"],
        "interval_bits": args.bits,
        "count": args.count,
        "seed_label": args.seed,
        "record_format": "one JSON object per line; first line is metadata",
    }
    with args.output.open("w", encoding="utf-8") as handle:
        handle.write(json.dumps(metadata, sort_keys=True) + "\n")
        for row in rows:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
    print(f"Wrote {len(rows)} synthetic targets to {args.output}")
    print(f"Scalar interval: [0x{lower:x}, 0x{lower + width // 2 - 1:x}]")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
