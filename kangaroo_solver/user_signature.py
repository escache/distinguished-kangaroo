"""User ECDSA signature whose manual nonce is the Puzzle #160 private key."""

from __future__ import annotations

import hashlib

from .secp256k1 import N

MESSAGE = b"What is the nonce value of this message representing?"
Z = int.from_bytes(hashlib.sha256(MESSAGE).digest(), "big")

R = 0xE0A8B039282FAF6FE0FD769CFBC4B6B4CF8758BA68220EAC420E32B91DDFA673
S = 0x14B9D3E76C5B1629ECF97FFF95D7A4BBDAC87CC26099ADA28066C6FF1EB91913

SIGNER_PUBLIC_KEY = "035bc34b30e08926f04d1c766401a5b6842574e306c7b7224ff0ac6f82e550f493"
NONCE_PUBLIC_KEY = "02e0a8b039282faf6fe0fd769cfbc4b6b4cf8758ba68220eac420e32b91ddfa673"

# k ≡ (z/s) + (r/s)·d (mod n), where k is the Puzzle #160 key and d the signer key.
A = (Z * pow(S, -1, N)) % N  # z/s
B = (R * pow(S, -1, N)) % N  # r/s

PUZZLE_NUMBER = 160
RANGE_MIN = 1 << 159
RANGE_MAX = (1 << 160) - 1


def recover_signer_private_key(nonce_key: int) -> int:
    """Given k (Puzzle #160 key / manual nonce), recover signer d. No ECDLP needed."""
    return ((nonce_key - A) * pow(B, -1, N)) % N


def recover_nonce_from_signer(signer_key: int) -> int:
    """Given signer d, recover k = (z/s) + (r/s)·d. No ECDLP needed."""
    return (A + B * signer_key) % N
