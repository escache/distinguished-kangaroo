#!/usr/bin/env python3
"""Test legacy Electrum (pre-BIP32) consecutive keys under the puzzle mask.

Electrum v1 derives a master scalar by iterating SHA256 100,000 times over the
ASCII hexadecimal seed.  Child ``(change, index)`` is then::

    z = SHA256(SHA256(f"{index}:{change}:" || mpk))
    child = (master + int(z)) mod secp256k1_n

The puzzle creator described masking consecutive deterministic-wallet keys.
This oracle tests the four plausible mappings (receive/change and zero/one
based indices) against every solved key.  Its seed catalog is deliberately
bounded; failure is not evidence against Electrum v1 with an unknown strong
seed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from analyze_creator_generator import DEFAULT_SEEDS, load_puzzles, lore_seeds
from kangaroo_solver.bip32 import puzzle_mask
from kangaroo_solver.secp256k1 import N, scalar_mul


@dataclass(frozen=True)
class Result:
    seed_label: str
    material: str
    change: int
    index_origin: int
    exact_indices: list[int]
    exact_count: int
    longest_prefix: int
    first_failure: int | None


def sha256d(data: bytes) -> bytes:
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()


def stretch_key(hex_seed: str, rounds: int = 100_000) -> int:
    """Electrum ``Old_KeyStore.stretch_key`` using its ASCII-hex contract."""
    encoded = hex_seed.encode("ascii")
    value = encoded
    for _ in range(rounds):
        value = hashlib.sha256(value + encoded).digest()
    return int.from_bytes(value, "big")


def master_public_key(master: int) -> bytes:
    point = scalar_mul(master % N)
    if point is None:
        raise ValueError("invalid Electrum v1 master scalar")
    x, y = point
    return x.to_bytes(32, "big") + y.to_bytes(32, "big")


def child_key(master: int, mpk: bytes, change: int, index: int) -> int:
    prefix = f"{index}:{change}:".encode("ascii")
    sequence = int.from_bytes(sha256d(prefix + mpk), "big")
    return (master + sequence) % N


def seed_variants(raw: bytes | int | str) -> list[tuple[str, str]]:
    """Plausible hex-seed encodings; labels make the bounded guesses explicit."""
    if isinstance(raw, int):
        plain = f"{raw:x}"
        if len(plain) % 2:
            plain = "0" + plain
        return [("integer-hex", plain), ("integer-32byte-hex", f"{raw:064x}")]
    data = raw if isinstance(raw, bytes) else raw.encode("utf-8")
    out = [("utf8-as-hex", data.hex()), ("sha256-utf8-hex", hashlib.sha256(data).hexdigest())]
    if isinstance(raw, str):
        try:
            bytes.fromhex(raw)
        except ValueError:
            pass
        else:
            if raw and len(raw) % 2 == 0:
                out.insert(0, ("literal-hex", raw.lower()))
    # Preserve order while removing duplicate material.
    seen: set[str] = set()
    return [(label, value) for label, value in out if not (value in seen or seen.add(value))]


def score(hex_seed: str, seed_label: str, material: str, change: int,
          index_origin: int, solved: list) -> Result:
    master = stretch_key(hex_seed) % N
    mpk = master_public_key(master)
    exact: list[int] = []
    prefix = 0
    first_failure: int | None = None
    for puzzle in solved:
        index = puzzle.bits - 1 + index_origin
        predicted = puzzle_mask(child_key(master, mpk, change, index), puzzle.bits)
        hit = predicted == puzzle.private_key
        if hit:
            exact.append(puzzle.bits)
        if puzzle.bits == prefix + 1 and hit:
            prefix += 1
        elif first_failure is None and puzzle.bits == prefix + 1:
            first_failure = puzzle.bits
    return Result(seed_label, material, change, index_origin, exact, len(exact), prefix, first_failure)


def run(use_lore: bool, extra_seeds: list[str]) -> dict:
    seeds: list[bytes | int | str] = list(lore_seeds() if use_lore else DEFAULT_SEEDS)
    seeds.extend(extra_seeds)
    solved = [p for p in load_puzzles() if p.solved]
    started = time.time()
    results: list[Result] = []
    unique: set[tuple[str, str]] = set()
    for raw in seeds:
        label = raw.hex() if isinstance(raw, bytes) else str(raw)
        for material, hex_seed in seed_variants(raw):
            identity = (material, hex_seed)
            if identity in unique:
                continue
            unique.add(identity)
            for change in (0, 1):
                for origin in (0, 1):
                    results.append(score(hex_seed, label, material, change, origin, solved))
    ranked = sorted(results, key=lambda row: (-row.longest_prefix, -row.exact_count,
                                               row.seed_label, row.material,
                                               row.change, row.index_origin))
    return {
        "schema_version": 1,
        "contract": {
            "wallet": "Electrum v1 Old_KeyStore derivation",
            "mask": "2^(n-1) + (child & (2^(n-1)-1))",
            "branches": [0, 1],
            "index_origins": [0, 1],
            "non_claims": [
                "the bounded candidate catalog does not exhaust Electrum v1 seeds",
                "arbitrary text-to-hex variants are hypotheses, not Electrum mnemonic decoding",
                "small-index exact matches are expected by chance",
            ],
        },
        "input": {"solved_keys": len(solved), "unique_seed_materials": len(unique)},
        "runtime_seconds": time.time() - started,
        "best": asdict(ranked[0]),
        "results": [asdict(row) for row in ranked],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lore", action="store_true", help="test the larger local lore catalog")
    parser.add_argument("--seed", action="append", default=[], help="additional text seed hypothesis")
    parser.add_argument("--json", type=Path,
                        default=ROOT / "output" / "electrum_v1_mask_report.json")
    args = parser.parse_args()
    report = run(args.lore, args.seed)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    best = report["best"]
    print(f"seed_materials={report['input']['unique_seed_materials']}")
    print(f"best={best['seed_label']!r}/{best['material']} change={best['change']} "
          f"origin={best['index_origin']} prefix={best['longest_prefix']} "
          f"exact={best['exact_indices']}")
    print(f"runtime={report['runtime_seconds']:.3f}s")
    print(f"report={args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
