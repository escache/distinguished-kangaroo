#!/usr/bin/env python3
"""Bounded oracle for legacy Bitcoin Armory chains under the puzzle mask.

This reproduces BitcoinArmory commit 2a6fc535's legacy chain exactly:

* chaincode = Armory-HMAC-SHA256(hash256(root), fixed ASCII label)
* child = parent * (chaincode XOR hash256(uncompressed(parent*G))) mod n

Armory's historical Python ``HMAC`` pads SHA256 keys to 32 bytes (the digest
size), not SHA256's standard 64-byte block size.  ``armory_hmac256`` preserves
that compatibility detail deliberately.

The seed catalog is bounded.  A miss rejects only the listed root encodings;
it does not reject Armory chains rooted in an unknown random 256-bit scalar.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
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

ARMORY_COMMIT = "2a6fc5355bb0c6fe26e387ccba30a5baafe8cd98"
CHAINCODE_LABEL = b"Derive Chaincode from Root Key"


@dataclass(frozen=True)
class Result:
    seed_label: str
    root_encoding: str
    first_output: str
    exact_indices: list[int]
    exact_count: int
    longest_prefix: int
    first_failure: int | None


def sha256d(data: bytes) -> bytes:
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()


def armory_hmac256(key: bytes, message: bytes) -> bytes:
    """Armory 0.93-era compatibility HMAC (32-byte pad, not RFC 2104)."""
    if len(key) > 32:
        key = hashlib.sha256(key).digest()
    padded = key.ljust(32, b"\x00")
    outer = bytes(value ^ 0x5C for value in padded)
    inner = bytes(value ^ 0x36 for value in padded)
    return hashlib.sha256(outer + hashlib.sha256(inner + message).digest()).digest()


def derive_chaincode(root: int) -> bytes:
    root_bytes = root.to_bytes(32, "big")
    return armory_hmac256(sha256d(root_bytes), CHAINCODE_LABEL)


def uncompressed_pubkey(private_key: int) -> bytes:
    point = scalar_mul(private_key)
    if point is None:
        raise ValueError("invalid zero private key")
    x, y = point
    return b"\x04" + x.to_bytes(32, "big") + y.to_bytes(32, "big")


def chained_child(parent: int, chaincode: bytes) -> int:
    multiplier = int.from_bytes(
        bytes(a ^ b for a, b in zip(sha256d(uncompressed_pubkey(parent)), chaincode)),
        "big",
    )
    return (parent * multiplier) % N


def root_variants(raw: bytes | int | str) -> list[tuple[str, int]]:
    """Explicit, bounded mappings from catalog material to a 32-byte scalar."""
    if isinstance(raw, int):
        data = raw.to_bytes(max(1, (raw.bit_length() + 7) // 8), "big")
        candidates = [("integer", raw), ("sha256-minimal", int.from_bytes(hashlib.sha256(data).digest(), "big")),
                      ("hash256-minimal", int.from_bytes(sha256d(data), "big"))]
    else:
        data = raw if isinstance(raw, bytes) else raw.encode("utf-8")
        candidates = [
            ("sha256", int.from_bytes(hashlib.sha256(data).digest(), "big")),
            ("hash256", int.from_bytes(sha256d(data), "big")),
        ]
        if 0 < len(data) <= 32:
            candidates.extend([
                ("zero-pad-left", int.from_bytes(data.rjust(32, b"\x00"), "big")),
                ("zero-pad-right", int.from_bytes(data.ljust(32, b"\x00"), "big")),
            ])
        if isinstance(raw, str):
            try:
                decoded = bytes.fromhex(raw)
            except ValueError:
                decoded = b""
            if 0 < len(decoded) <= 32:
                candidates.append(("literal-hex", int.from_bytes(decoded.rjust(32, b"\x00"), "big")))

    seen: set[int] = set()
    return [(label, value % N) for label, value in candidates
            if value % N and not (value % N in seen or seen.add(value % N))]


def generated_keys(root: int, count: int, first_output: str) -> list[int]:
    chaincode = derive_chaincode(root)
    current = root
    output: list[int] = []
    if first_output == "root":
        output.append(current)
    while len(output) < count:
        current = chained_child(current, chaincode)
        if current == 0:
            raise ValueError("Armory chain reached invalid zero scalar")
        output.append(current)
    return output


def score(root: int, seed_label: str, encoding: str, first_output: str, solved: list) -> Result:
    # The claim requires an exact prefix, so stop at the first contradiction.
    # Computing later chance matches adds cost but no evidentiary value.
    chaincode = derive_chaincode(root)
    current = root
    if first_output == "child-0":
        current = chained_child(current, chaincode)
    exact: list[int] = []
    first_failure: int | None = None
    for puzzle in solved:
        predicted = puzzle_mask(current, puzzle.bits)
        hit = predicted == puzzle.private_key
        if not hit:
            first_failure = puzzle.bits
            break
        exact.append(puzzle.bits)
        current = chained_child(current, chaincode)
    return Result(seed_label, encoding, first_output, exact, len(exact), len(exact), first_failure)


def run(use_lore: bool, extra_seeds: list[str]) -> dict:
    seeds: list[bytes | int | str] = list(lore_seeds() if use_lore else DEFAULT_SEEDS)
    seeds.extend(extra_seeds)
    solved = [p for p in load_puzzles() if p.solved]
    started = time.time()
    results: list[Result] = []
    seen_roots: set[int] = set()
    for raw in seeds:
        seed_label = raw.hex() if isinstance(raw, bytes) else str(raw)
        for encoding, root in root_variants(raw):
            if root in seen_roots:
                continue
            seen_roots.add(root)
            for first_output in ("root", "child-0"):
                results.append(score(root, seed_label, encoding, first_output, solved))
    ranked = sorted(results, key=lambda row: (-row.longest_prefix, -row.exact_count,
                                               row.seed_label, row.root_encoding,
                                               row.first_output))
    return {
        "schema_version": 1,
        "provenance": {
            "bitcoin_armory_commit": ARMORY_COMMIT,
            "source_checkout": "/tmp/BitcoinArmory",
        },
        "contract": {
            "wallet": "legacy Bitcoin Armory multiplicative deterministic chain",
            "mask": "2^(n-1) + (wallet_key & (2^(n-1)-1))",
            "first_outputs": ["root", "child-0"],
            "stopping_rule": "first known-key mismatch (exact-prefix rejection)",
            "non_claims": [
                "the bounded root catalog does not exhaust 256-bit Armory roots",
                "a small-index match is expected by chance",
                "no unknown is solved unless its derived compressed address matches exactly",
            ],
        },
        "input": {"solved_keys": len(solved), "unique_roots": len(seen_roots)},
        "environment": {"python": platform.python_version(), "platform": platform.platform()},
        "runtime_seconds": time.time() - started,
        "best": asdict(ranked[0]),
        "results": [asdict(row) for row in ranked],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lore", action="store_true", help="test the larger local lore catalog")
    parser.add_argument("--seed", action="append", default=[], help="additional text-root hypothesis")
    parser.add_argument("--json", type=Path,
                        default=ROOT / "output" / "armory_mask_report.json")
    args = parser.parse_args()
    report = run(args.lore, args.seed)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    best = report["best"]
    print(f"unique_roots={report['input']['unique_roots']}")
    print(f"best={best['seed_label']!r}/{best['root_encoding']} "
          f"first={best['first_output']} prefix={best['longest_prefix']} "
          f"exact={best['exact_indices']}")
    print(f"runtime={report['runtime_seconds']:.3f}s")
    print(f"report={args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
