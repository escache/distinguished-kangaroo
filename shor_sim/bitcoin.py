"""Bitcoin puzzle private-key corpus for Shor circuit targets.

Loads the 82 known puzzle private keys from ``data/puzzle_targets.csv`` and
maps each 32-byte scalar to a deterministic 256-bit semiprime challenge
``N = p * q`` suitable for Shor's factoring circuit.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from pathlib import Path

from .primes import is_prime, randprime

DEFAULT_CSV = Path(__file__).resolve().parent.parent / "data" / "puzzle_targets.csv"


@dataclass(frozen=True)
class BitcoinKeyTarget:
    """A known Bitcoin puzzle private key and its Shor challenge."""

    puzzle_number: int
    private_key: int          # 256-bit scalar (32 bytes)
    private_key_hex: str        # zero-padded 64-char hex
    address: str
    public_key: str
    n: int                      # 256-bit semiprime challenge
    p: int                      # prime factor (128-bit)
    q: int                      # prime factor (128-bit)
    base: int                   # coprime base for modular exponentiation


def _parse_hex_key(hex_str: str) -> int:
    return int(hex_str.strip(), 16)


def _nearest_prime_above(n: int, rng_seed: int) -> int:
    """Return a prime >= n, searching upward with a deterministic fallback."""
    if n < 2:
        n = 2
    if is_prime(n):
        return n
    # Deterministic search window before falling back to randprime.
    for delta in range(1, 10_000):
        for candidate in (n + delta, n - delta if n - delta >= 2 else 0):
            if candidate >= 2 and is_prime(candidate):
                return candidate
    import random

    return randprime(n, n + 1 << 20, random.Random(rng_seed))


def semiprime_from_private_key(
    key: int,
    *,
    bit_length: int = 256,
) -> tuple[int, int, int, int]:
    """Map a 32-byte Bitcoin private key to ``(N, p, q, base)``.

    SHA-256 splits the key into two 128-bit seeds; each seed anchors a
    ~``bit_length/2``-bit prime factor so ``N`` is a ``bit_length``-bit semiprime.
    The Shor base ``a`` is derived from ``SHA-256(key || b'base')`` and reduced
    until ``gcd(a, N) = 1``.
    """
    if not (0 < key < 1 << 256):
        raise ValueError("private key must be a non-zero 256-bit integer")

    half = bit_length // 2
    key_bytes = key.to_bytes(32, "big")
    lo_digest = hashlib.sha256(key_bytes + b":lo").digest()
    hi_digest = hashlib.sha256(key_bytes + b":hi").digest()
    lo_mask = (1 << half) - 1
    hi_mask = lo_mask
    lo_seed = int.from_bytes(lo_digest[: (half + 7) // 8], "big") & lo_mask
    hi_seed = int.from_bytes(hi_digest[: (half + 7) // 8], "big") & hi_mask
    lo_seed |= 1 << (half - 1)
    hi_seed |= 1 << (half - 1)

    p = _nearest_prime_above(lo_seed, rng_seed=key & 0xFFFF_FFFF)
    q = _nearest_prime_above(hi_seed, rng_seed=(key >> 32) & 0xFFFF_FFFF)
    if p > q:
        p, q = q, p
    if p == q:
        q = _nearest_prime_above(q + 2, rng_seed=key ^ 0xDEAD_BEEF)

    n = p * q
    digest = hashlib.sha256(key_bytes + b":base").digest()
    base = int.from_bytes(digest, "big") % (n - 1)
    if base < 2:
        base = 2
    while math.gcd(base, n) != 1:
        base = (base + 1) % n
        if base < 2:
            base = 2

    return n, p, q, base


def load_known_keys(path: Path | str = DEFAULT_CSV) -> list[BitcoinKeyTarget]:
    """Load all puzzle targets that have a known private key."""
    import csv

    targets: list[BitcoinKeyTarget] = []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            pk_hex = row.get("private_key", "").strip()
            if not pk_hex:
                continue
            key = _parse_hex_key(pk_hex)
            n, p, q, base = semiprime_from_private_key(key)
            targets.append(
                BitcoinKeyTarget(
                    puzzle_number=int(row["bits"]),
                    private_key=key,
                    private_key_hex=pk_hex.zfill(64),
                    address=row["address"],
                    public_key=row.get("public_key", "").strip(),
                    n=n,
                    p=p,
                    q=q,
                    base=base,
                )
            )
    return targets


def get_key_target(
    puzzle_number: int,
    path: Path | str = DEFAULT_CSV,
) -> BitcoinKeyTarget | None:
    """Return the Shor target for a specific puzzle number, if solved."""
    for t in load_known_keys(path):
        if t.puzzle_number == puzzle_number:
            return t
    return None
