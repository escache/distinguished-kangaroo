#!/usr/bin/env python3
"""Verify a C-Theory / kangaroo solution against puzzle #135 pubkey."""

from __future__ import annotations

import re
import sys
from pathlib import Path

# Minimal secp256k1 check without full repo if run standalone
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.secp256k1 import verify_private_key


def parse_key(path: Path) -> int:
    text = path.read_text()
    for pat in (
        r"private_key=([0-9a-fA-F]+)",
        r"privkey[=:\s]+([0-9a-fA-F]+)",
        r"([0-9a-fA-F]{64})",
    ):
        m = re.search(pat, text, re.I)
        if m:
            return int(m.group(1), 16)
    raise ValueError(f"No private key found in {path}")


def main() -> int:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "output/SOLVED.txt")
    if not path.exists():
        print(f"Missing {path}", file=sys.stderr)
        return 1

    k = parse_key(path)
    p = get_puzzle(135)
    if not p or not p.public_key:
        print("puzzle #135 not in database", file=sys.stderr)
        return 1

    ok = verify_private_key(k, p.public_key)
    in_range = p.range_min <= k <= p.range_max

    print(f"puzzle   : #135")
    print(f"address  : {p.address}")
    print(f"pubkey   : {p.public_key}")
    print(f"key      : {k:#x}")
    print(f"in_range : {in_range}")
    print(f"verify   : {'PASS' if ok else 'FAIL'}")

    return 0 if ok and in_range else 1


if __name__ == "__main__":
    raise SystemExit(main())
