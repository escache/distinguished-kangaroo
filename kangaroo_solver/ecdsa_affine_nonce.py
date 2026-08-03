"""
ECDSA private-key recovery when two nonces are affinely related.

Implements Gilchrist, Buchanan & Finlow-Bates, "Breaking ECDSA with Two
Affinely Related Nonces" (arXiv:2504.13737, 2025).

Given signatures (r1, s1) and (r2, s2) over message hashes z1, z2, if
k2 ≡ a·k1 + b (mod n) with known (a, b), the private key is recovered in
closed form (paper eq. 15) — no lattice reduction or brute force when the
relation is known.

This module is for **testing and ECDSA misuse analysis**; Bitcoin puzzle
hunt targets are pubkey-only and do not expose signature pairs.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from .secp256k1 import G, N, scalar_mul, verify_private_key


@dataclass(frozen=True)
class ECDSASignature:
    """One ECDSA signature component pair with message hash z."""

    z: int
    r: int
    s: int

    def __post_init__(self) -> None:
        object.__setattr__(self, "z", self.z % N)
        object.__setattr__(self, "r", self.r % N)
        object.__setattr__(self, "s", self.s % N)


def message_hash(message: bytes) -> int:
    """SHA-256 message digest as integer mod n (Bitcoin-style)."""
    return int.from_bytes(hashlib.sha256(message).digest(), "big") % N


def sign_with_nonce(private_key: int, z: int, k: int) -> ECDSASignature:
    """ECDSA sign with explicit nonce k (testing only — never use in production)."""
    d = private_key % N
    k %= N
    if k == 0:
        raise ValueError("nonce k must be non-zero")
    pt = scalar_mul(k)
    if pt is None:
        raise ValueError("invalid nonce point")
    r = pt[0] % N
    if r == 0:
        raise ValueError("r is zero — pick another nonce")
    s = (pow(k, -1, N) * (z + r * d)) % N
    if s == 0:
        raise ValueError("s is zero — pick another nonce")
    return ECDSASignature(z=z % N, r=r, s=s)


def recover_private_key_affine(
    sig1: ECDSASignature,
    sig2: ECDSASignature,
    *,
    a: int,
    b: int,
) -> int | None:
    """
    Recover private key from two signatures with k2 = a·k1 + b (mod n).

    Returns None when the denominator is zero (degenerate case).
    """
    z1, r1, s1 = sig1.z, sig1.r, sig1.s
    z2, r2, s2 = sig2.z, sig2.r, sig2.s
    a %= N
    b %= N
    numerator = (a * s2 * z1 - s1 * z2 + b * s1 * s2) % N
    denominator = (r2 * s1 - a * r1 * s2) % N
    if denominator == 0:
        return None
    return (numerator * pow(denominator, -1, N)) % N


def recover_private_key_nonce_reuse(
    sig1: ECDSASignature,
    sig2: ECDSASignature,
) -> tuple[int, int] | None:
    """
    Classic nonce-reuse attack (k1 = k2, r1 = r2).

    Returns (private_key, nonce_k) or None if degenerate.
    """
    if sig1.r != sig2.r:
        return None
    r = sig1.r
    ds = (sig1.s - sig2.s) % N
    if ds == 0:
        return None
    k = ((sig1.z - sig2.z) * pow(ds, -1, N)) % N
    d = ((sig1.s * k - sig1.z) * pow(r, -1, N)) % N
    return d, k


def sign_affine_pair(
    private_key: int,
    k1: int,
    *,
    a: int,
    b: int,
    message1: bytes,
    message2: bytes,
) -> tuple[ECDSASignature, ECDSASignature, int]:
    """Generate two signatures with k2 = a·k1 + b (mod n). Returns (sig1, sig2, k2)."""
    k2 = (a * (k1 % N) + b) % N
    z1 = message_hash(message1)
    z2 = message_hash(message2)
    return sign_with_nonce(private_key, z1, k1), sign_with_nonce(private_key, z2, k2), k2


def brute_affine_coefficients(
    sig1: ECDSASignature,
    sig2: ECDSASignature,
    pubkey_hex: str,
    *,
    a_range: range = range(-8, 9),
    b_range: range = range(-8, 9),
) -> list[dict[str, int | str]]:
    """
    Search small (a, b) and return candidates whose recovered key verifies.

    Paper §4.1: feasible when constants are small or predictable.
    """
    hits: list[dict[str, int | str]] = []
    for a in a_range:
        for b in b_range:
            d = recover_private_key_affine(sig1, sig2, a=a, b=b)
            if d is not None and verify_private_key(d, pubkey_hex):
                hits.append({"a": a, "b": b, "private_key": d})
    return hits


def synthetic_roundtrip(
    private_key: int,
    *,
    a: int,
    b: int,
    k1: int,
    same_message: bool = False,
) -> dict[str, object]:
    """End-to-end: sign with affine nonces → recover → verify."""
    msg = b"Affinely related nonces are insecure"
    m1 = msg
    m2 = msg if same_message else msg + b" (second)"
    sig1, sig2, k2 = sign_affine_pair(private_key, k1, a=a, b=b, message1=m1, message2=m2)
    recovered = recover_private_key_affine(sig1, sig2, a=a, b=b)
    pub = scalar_mul(private_key)
    from .secp256k1 import compress_pubkey

    pubkey_hex = compress_pubkey(pub) if pub else ""
    ok = recovered == private_key % N and verify_private_key(recovered, pubkey_hex)
    return {
        "private_key": private_key % N,
        "k1": k1 % N,
        "k2": k2,
        "a": a,
        "b": b,
        "same_message": same_message,
        "recovered": recovered,
        "success": ok,
        "pubkey": pubkey_hex,
    }
