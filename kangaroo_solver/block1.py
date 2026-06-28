"""Bitcoin Block 1 coinbase ECDLP target (Aranyn manual-nonce puzzle)."""

from __future__ import annotations

import hashlib
from .puzzle_db import PuzzleTarget
from .secp256k1 import N

# Block 1 coinbase P2PK (tx 0e3e2357e806b6cdb1f70b54c3a3a17b6714ee1f0e68bebb44a74b1efd512098)
PUBLIC_KEY_COMPRESSED = (
    "0296b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52"
)
PUBLIC_KEY_UNCOMPRESSED = (
    "0496b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52"
    "da7589379515d4e0a604f8141781e62294721166bf621e73a82cbf2342c858ee"
)
ADDRESS_UNCOMPRESSED = "12c6DSiU4Rq3P4ZxziKxzrL5LmMBrzjrJX"
ADDRESS_COMPRESSED = "1PKW9GWX2P2JhCSR17BXa4B8MJ4ozUjW9Y"
COINBASE_TXID = "0e3e2357e806b6cdb1f70b54c3a3a17b6714ee1f0e68bebb44a74b1efd512098"

# Aranyn puzzle signature (signer P = 03fb92f331…)
SIGNER_PUBLIC_KEY = "03fb92f331409229835e8b30574e5da41cdb5a5f6340f36568d64d0415d67f5733"
R = 0x96B538E853519C726A2C91E61EC11600AE1390813A627C66FB8BE7947BE63C52
S = 0x73AACE427D8715464D2D0D74631C632C754BB40E33AFBF392C4F646F9D84FC7D
MESSAGE = (
    b"Aranyn is backed by the wallet with private key used as manual nonce "
    b"in this DER signature."
)
Z = int.from_bytes(hashlib.sha256(MESSAGE).digest(), "big")

# Linear decomposition (always holds for this signature):
#   R = (z/s)·G + (r/s)·P   and   w ≡ (z/s) + (r/s)·d   (mod n)
# where w is the manual nonce (Block 1 key) and d is the signer key.
A = (Z * pow(S, -1, N)) % N  # z/s
B = (R * pow(S, -1, N)) % N  # r/s

# Trailing 138 bits from distinguished-point binary (possible range hint; unconfirmed)
TRAILING_138 = 0x677C41C59A37363851BBA21A2DB1A8EB95

RANGE_FULL_MIN = 1
RANGE_FULL_MAX = N - 1


def _hash160_compressed() -> str:
    pub = bytes.fromhex(PUBLIC_KEY_COMPRESSED)
    h = hashlib.new("ripemd160", hashlib.sha256(pub).digest()).digest()
    return h.hex()


def get_block1_target(
    range_min: int | None = None,
    range_max: int | None = None,
) -> PuzzleTarget:
    """PuzzleTarget for w where w*G = Block 1 coinbase pubkey R."""
    return PuzzleTarget(
        number=1,
        range_min=range_min if range_min is not None else RANGE_FULL_MIN,
        range_max=range_max if range_max is not None else RANGE_FULL_MAX,
        address=ADDRESS_UNCOMPRESSED,
        hash160=_hash160_compressed(),
        public_key=PUBLIC_KEY_COMPRESSED,
        private_key="",
        solved=False,
    )


def recover_signer_private_key(wallet_key: int) -> int:
    """Given w (Block 1 key / manual nonce), recover off-chain signer d for P."""
    return ((S * wallet_key - Z) * pow(R, -1, N)) % N


def recover_wallet_from_signer(signer_key: int) -> int:
    """Given signer d, recover wallet nonce w = (z/s) + (r/s)·d. No ECDLP needed."""
    return (A + B * signer_key) % N


def recover_signer_from_wallet(wallet_key: int) -> int:
    """Given wallet w, recover signer d = (w - z/s) · (r/s)⁻¹. No ECDLP needed."""
    return ((wallet_key - A) * pow(B, -1, N)) % N


def trailing_bit_range(bits: int = 66) -> tuple[int, int]:
    """Center a search window on the 138-bit trailing metadata (heuristic)."""
    half = 1 << (bits - 1)
    center = TRAILING_138 % N
    lo = max(RANGE_FULL_MIN, center - half)
    hi = min(RANGE_FULL_MAX, center + half - 1)
    return lo, hi
