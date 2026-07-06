"""Optional accelerated EC backend (coincurve → libsecp256k1)."""

from __future__ import annotations

from functools import lru_cache

from . import secp256k1 as _py

_BACKEND = "python"
_PublicKey = None
_PrivateKey = None

try:
    from coincurve import PrivateKey as _PrivateKey
    from coincurve import PublicKey as _PublicKey

    _BACKEND = "coincurve"
except ImportError:
    pass


def backend_name() -> str:
    return _BACKEND


def decompress_pubkey(pub_hex: str) -> tuple[int, int]:
    if _BACKEND == "coincurve":
        pub = pub_hex.lower().removeprefix("0x")
        pk = _PublicKey(bytes.fromhex(pub))
        return pk.point()
    return _py.decompress_pubkey(pub_hex)


def scalar_mul(k: int, point: tuple[int, int] = _py.G) -> tuple[int, int] | None:
    k %= _py.N
    if k == 0:
        return None
    if _BACKEND == "coincurve" and point == _py.G:
        return _PrivateKey(k.to_bytes(32, "big")).public_key.point()
    return _py.scalar_mul(k, point)


def point_add(a: tuple[int, int] | None, b: tuple[int, int] | None) -> tuple[int, int] | None:
    # Python point_add is faster than coincurve PublicKey.combine per hop.
    return _py.point_add(a, b)


@lru_cache(maxsize=32)
def cached_pubkey_point(pubkey_hex: str) -> tuple[int, int]:
    return decompress_pubkey(pubkey_hex)


def verify_private_key(d: int, target_pubkey: str) -> bool:
    if _BACKEND == "coincurve":
        try:
            pk = _PrivateKey(d.to_bytes(32, "big"))
            return pk.public_key.format(compressed=True).hex() == target_pubkey.lower().removeprefix("0x")
        except Exception:
            return False
    return scalar_mul(d) == cached_pubkey_point(target_pubkey)
