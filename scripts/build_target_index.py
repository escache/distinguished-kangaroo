#!/usr/bin/env python3
"""Build a packed sorted hash160 index for one or more Bitcoin addresses."""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from build_loyce_index import b58decode, bech32_hash160  # noqa: E402


def hash160_for_address(address: str) -> bytes:
    if address.startswith(("bc1", "tb1")):
        return bech32_hash160(address)
    body = b58decode(address)
    if len(body) != 21:
        raise ValueError(f"unexpected base58 payload length for {address}")
    return body[1:]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("addresses", nargs="+", help="Bitcoin addresses to index")
    ap.add_argument("-o", "--output", type=Path, required=True, help="Output .h160 path")
    args = ap.parse_args()

    records: list[bytes] = []
    for addr in args.addresses:
        h160 = hash160_for_address(addr)
        records.append(h160)
        print(f"  {addr} -> {h160.hex()}")
    records = sorted(set(records))
    args.output.write_bytes(b"".join(records))
    print(f"wrote {len(records)} hash160 record(s) to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
