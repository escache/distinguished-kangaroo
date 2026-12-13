"""BIP32 / CoinVault-style HD key derivation (dependency-free).

Implements the subset needed to test the puzzle-creator hypothesis:

  ``k_n = 2**(n-1) + (wallet_key_n & (2**(n-1) - 1))``

where ``wallet_key_n`` is a child private key from a BIP32 tree (as used by
Ciphrex CoinVault / mSIGNA CoinCore, Electrum 2.x, and other 2014–2015 HD
wallets).

References
----------
- BIP-0032
- ciphrex/mSIGNA ``deps/CoinCore/src/hdkeys.h`` (``HDSeed``, ``HDKeychain``)
"""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass

from .secp256k1 import G, N, compress_pubkey, scalar_mul

BITCOIN_SEED = b"Bitcoin seed"
HARDENED = 0x80000000
CURVE_ORDER = N


def hmac_sha512(key: bytes, data: bytes) -> bytes:
    return hmac.new(key, data, hashlib.sha512).digest()


def _ser32(i: int) -> bytes:
    return i.to_bytes(4, "big")


def _ser256(k: int) -> bytes:
    return (k % CURVE_ORDER).to_bytes(32, "big")


def _parse256(b: bytes) -> int:
    return int.from_bytes(b, "big")


@dataclass(frozen=True)
class HDKey:
    """BIP32 extended private key (depth/fingerprint omitted — unused here)."""

    key: int
    chain_code: bytes
    depth: int = 0
    child_num: int = 0

    def __post_init__(self) -> None:
        if not (0 < self.key < CURVE_ORDER):
            raise ValueError("invalid private key")
        if len(self.chain_code) != 32:
            raise ValueError("chain code must be 32 bytes")


def master_from_seed(seed: bytes, *, coin_seed: bytes = BITCOIN_SEED) -> HDKey:
    """BIP32 / CoinVault ``HDSeed``: HMAC-SHA512(coin_seed, seed)."""
    if not seed:
        # Empty seed is allowed for oracle sweeps; HMAC still defined.
        seed = b""
    digest = hmac_sha512(coin_seed, seed)
    key = _parse256(digest[:32])
    if key == 0 or key >= CURVE_ORDER:
        raise ValueError("invalid master key from seed")
    return HDKey(key=key, chain_code=digest[32:], depth=0, child_num=0)


def ckd_priv(parent: HDKey, index: int) -> HDKey:
    """BIP32 child key derivation (private → private), hardened or not."""
    if not (0 <= index <= 0xFFFFFFFF):
        raise ValueError("index out of range")
    hardened = bool(index & HARDENED)
    if hardened:
        data = b"\x00" + _ser256(parent.key) + _ser32(index)
    else:
        point = scalar_mul(parent.key, G)
        if point is None:
            raise ValueError("parent key multiplies to infinity")
        data = bytes.fromhex(compress_pubkey(point)) + _ser32(index)
    digest = hmac_sha512(parent.chain_code, data)
    il = _parse256(digest[:32])
    if il >= CURVE_ORDER:
        raise ValueError("invalid IL")
    child_key = (il + parent.key) % CURVE_ORDER
    if child_key == 0:
        raise ValueError("invalid child key")
    return HDKey(
        key=child_key,
        chain_code=digest[32:],
        depth=parent.depth + 1,
        child_num=index,
    )


def derive_path(master: HDKey, path: str) -> HDKey:
    """Derive ``m/...`` path. Accepts ``'`` or ``h`` / ``H`` for hardened."""
    path = path.strip()
    if path.startswith("m/"):
        path = path[2:]
    elif path == "m":
        return master
    elif path.startswith("m"):
        path = path[1:].lstrip("/")
    node = master
    if not path:
        return node
    for part in path.split("/"):
        if not part:
            continue
        hardened = part[-1] in "'hH"
        num_s = part[:-1] if hardened else part
        index = int(num_s)
        if hardened:
            index |= HARDENED
        node = ckd_priv(node, index)
    return node


def puzzle_mask(wallet_key: int, n: int) -> int:
    """Creator mask: leading ``000…0001`` of width ``n`` bits.

    ``k = 2**(n-1) + (wallet_key & (2**(n-1) - 1))``
    """
    if n < 1:
        raise ValueError("n must be >= 1")
    if n >= 256:
        return wallet_key % CURVE_ORDER
    lo_mask = (1 << (n - 1)) - 1
    return (1 << (n - 1)) + (wallet_key & lo_mask)


# Path templates: ``{n}`` → puzzle bit-length / index.
# CoinVault ``getPrivateSigningKey(i)`` is effectively ``m/i`` (i >= 1).
PATH_TEMPLATES: tuple[tuple[str, str], ...] = (
    ("coinvault_m/n", "m/{n}"),
    ("coinvault_m/n-1", "m/{n_minus}"),
    ("m/0/n", "m/0/{n}"),
    ("m/0'/n", "m/0'/{n}"),
    ("electrum_m/0'/0/n", "m/0'/0/{n}"),
    ("electrum_m/0'/1/n", "m/0'/1/{n}"),
    ("bip44_recv", "m/44'/0'/0'/0/{n}"),
    ("bip44_change", "m/44'/0'/0'/1/{n}"),
    ("m/n'", "m/{n}'"),
)


def seed_material_variants(raw: bytes | int | str) -> list[tuple[str, bytes]]:
    """Expand a catalog entry into BIP32 seed byte strings to try."""
    out: list[tuple[str, bytes]] = []
    seen: set[bytes] = set()

    def add(label: str, b: bytes) -> None:
        if b not in seen:
            seen.add(b)
            out.append((label, b))

    if isinstance(raw, int):
        add("int/min", raw.to_bytes(max(1, (raw.bit_length() + 7) // 8), "big") if raw else b"\x00")
        add("int/32be", raw.to_bytes(32, "big"))
        if raw < (1 << 32):
            add("int/4be", raw.to_bytes(4, "big"))
        return out

    if isinstance(raw, str):
        utf8 = raw.encode()
        add("utf8", utf8)
        add("sha256(utf8)", hashlib.sha256(utf8).digest())
        # Electrum 2.x stretched seed (PBKDF2 salt "electrum")
        stretched = hashlib.pbkdf2_hmac("sha512", utf8, b"electrum", 2048, dklen=64)
        add("electrum_pbkdf2", stretched)
        # BIP39-style (salt "mnemonic") — even for non-word strings
        bip39 = hashlib.pbkdf2_hmac("sha512", utf8, b"mnemonic", 2048, dklen=64)
        add("bip39_pbkdf2", bip39)
        return out

    # bytes
    add("raw", raw)
    add("sha256(raw)", hashlib.sha256(raw).digest())
    if len(raw) != 64:
        add("electrum_pbkdf2", hashlib.pbkdf2_hmac("sha512", raw, b"electrum", 2048, dklen=64))
        add("bip39_pbkdf2", hashlib.pbkdf2_hmac("sha512", raw, b"mnemonic", 2048, dklen=64))
    return out


def wallet_key_at(master: HDKey, template: str, n: int) -> int:
    path = template.format(n=n, n_minus=max(0, n - 1))
    return derive_path(master, path).key


def masked_key_at(master: HDKey, template: str, n: int) -> int:
    return puzzle_mask(wallet_key_at(master, template, n), n)
