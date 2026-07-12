#!/usr/bin/env python3
"""Recover puzzle #135 private key from Phase-3 D1 (RCKangaroo / kangaroo hit)."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from kangaroo_solver.ctheory import reconstruct_k  # noqa: E402
from kangaroo_solver.puzzle_db import get_puzzle  # noqa: E402
from kangaroo_solver.secp256k1 import verify_private_key  # noqa: E402

# TRAILING-prime slot: R2=32003, C2=0, Δ2=55703163 → R1
R1 = 32003**3 + 55703163
C1 = 2


def parse_d1(value: str) -> int:
    value = value.strip()
    if value.lower().startswith("0x"):
        return int(value, 16)
    if re.fullmatch(r"[0-9a-fA-F]+", value):
        return int(value, 16)
    return int(value, 10)


def load_d1_from_file(path: Path) -> int:
    text = path.read_text()
    for pat in (
        r"priv(?:ate)?[_\s]?key[=:\s]+([0-9a-fA-F]+)",
        r"D1[=:\s]+([0-9a-fA-F]+)",
        r"\b([0-9a-fA-F]{1,64})\b",
    ):
        m = re.search(pat, text, re.I)
        if m:
            return parse_d1(m.group(1))
    raise ValueError(f"No D1 / private key hex found in {path}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "d1",
        nargs="?",
        help="D1 hex from RCKangaroo RESULTS (or decimal)",
    )
    ap.add_argument(
        "-f",
        "--file",
        type=Path,
        help="Read D1 from RESULTS.TXT or similar",
    )
    ap.add_argument(
        "-o",
        "--out",
        type=Path,
        default=Path("output/SOLVED.txt"),
        help="Write verified k135 here (default: output/SOLVED.txt)",
    )
    args = ap.parse_args()

    if args.file:
        d1 = load_d1_from_file(args.file)
    elif args.d1:
        d1 = parse_d1(args.d1)
    else:
        ap.error("provide D1 hex or --file RESULTS.TXT")

    k = reconstruct_k(R1, C1, d1)
    p = get_puzzle(135)
    if not p or not p.public_key:
        print("puzzle #135 missing from database", file=sys.stderr)
        return 1

    ok = verify_private_key(k, p.public_key)
    in_range = p.range_min <= k <= p.range_max

    print(f"D1      = {d1}")
    print(f"k135    = {k:#x}")
    print(f"address = {p.address}")
    print(f"verify  = {'PASS' if ok else 'FAIL'}")
    print(f"in_range= {in_range}")

    if ok and in_range:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            f"puzzle=135\nprivate_key={k:064x}\naddress={p.address}\nD1={d1}\n"
        )
        print(f"written → {args.out}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
