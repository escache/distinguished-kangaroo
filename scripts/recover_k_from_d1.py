#!/usr/bin/env python3
"""Recover puzzle private key from Phase-3 D1 (RCKangaroo / kangaroo hit)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from kangaroo_solver.ctheory import reconstruct_k  # noqa: E402
from kangaroo_solver.puzzle_db import get_puzzle  # noqa: E402
from kangaroo_solver.secp256k1 import verify_private_key  # noqa: E402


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


def slot_from_manifest(manifest_path: Path, config_index: int | None) -> tuple[int, int]:
    data = json.loads(manifest_path.read_text())
    configs = data.get("configs") or []
    if not configs:
        raise ValueError(f"No configs in {manifest_path}")
    if config_index is None:
        cfg = configs[0]
    else:
        cfg = next((c for c in configs if c.get("id") == config_index), None)
        if cfg is None:
            cfg = configs[config_index]
    return int(cfg["r1"]), int(cfg["c1"])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("d1", nargs="?", help="D1 hex from RCKangaroo RESULTS (or decimal)")
    ap.add_argument("-f", "--file", type=Path, help="Read D1 from RESULTS.TXT or similar")
    ap.add_argument("--puzzle", type=int, default=135)
    ap.add_argument(
        "--manifest",
        type=Path,
        help="manifest.json with r1,c1 for the slot (required unless --r1/--c1)",
    )
    ap.add_argument("--config-index", type=int, default=None, help="Config id/index in manifest")
    ap.add_argument("--r1", type=int, default=None)
    ap.add_argument("--c1", type=int, default=None)
    ap.add_argument("-o", "--out", type=Path, default=Path("output/SOLVED.txt"))
    args = ap.parse_args()

    if args.file:
        d1 = load_d1_from_file(args.file)
    elif args.d1:
        d1 = parse_d1(args.d1)
    else:
        ap.error("provide D1 hex or --file RESULTS.TXT")

    if args.r1 is not None and args.c1 is not None:
        r1, c1 = args.r1, args.c1
    elif args.manifest:
        r1, c1 = slot_from_manifest(args.manifest, args.config_index)
    else:
        ap.error("provide --manifest or both --r1 and --c1")

    k = reconstruct_k(r1, c1, d1)
    p = get_puzzle(args.puzzle)
    if not p or not p.public_key:
        print(f"puzzle #{args.puzzle} missing from database", file=sys.stderr)
        return 1

    ok = verify_private_key(k, p.public_key)
    in_range = p.range_min <= k <= p.range_max

    print(f"D1      = {d1}")
    print(f"k{args.puzzle}    = {k:#x}")
    print(f"address = {p.address}")
    print(f"verify  = {'PASS' if ok else 'FAIL'}")
    print(f"in_range= {in_range}")

    if ok and in_range:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(
            f"puzzle={args.puzzle}\nprivate_key={k:064x}\naddress={p.address}\nD1={d1}\n"
            f"r1={r1}\nc1={c1}\n"
        )
        print(f"written → {args.out}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
