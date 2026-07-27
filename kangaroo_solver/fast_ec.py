"""Optional accelerated EC backend (coincurve → libsecp256k1)."""

from __future__ import annotations

import os
from functools import lru_cache

from . import secp256k1 as _py

_BACKEND = "python"
_PublicKey = None
_PrivateKey = None
_NativeHerd = None
_NATIVE_ENABLED = os.environ.get("KANGAROO_NATIVE", "1") != "0"

# GLV Shamir path helps only on the pure-Python backend; coincurve/libsecp256k1
# already uses GLV internally for k·G. Default off — enable with KANGAROO_GLV=1 to test.
_GLV_ENABLED = os.environ.get("KANGAROO_GLV", "0") != "0"

try:
    from coincurve import PrivateKey as _PrivateKey
    from coincurve import PublicKey as _PublicKey

    _BACKEND = "coincurve"
except ImportError:
    pass

if _NATIVE_ENABLED:
    try:
        from kangaroo_fast import KangarooHerd as _NativeHerd
    except ImportError:
        _NativeHerd = None


def backend_name() -> str:
    return _BACKEND


def native_available() -> bool:
    return _NativeHerd is not None


def _point_words(point: tuple[int, int] | None) -> tuple[int, ...] | None:
    if point is None:
        return None
    x, y = point
    return (
        (x >> 192) & ((1 << 64) - 1),
        (x >> 128) & ((1 << 64) - 1),
        (x >> 64) & ((1 << 64) - 1),
        x & ((1 << 64) - 1),
        (y >> 192) & ((1 << 64) - 1),
        (y >> 128) & ((1 << 64) - 1),
        (y >> 64) & ((1 << 64) - 1),
        y & ((1 << 64) - 1),
    )


def _distance_words(distance: int) -> tuple[int, int, int, int]:
    if not 0 <= distance < (1 << 256):
        raise OverflowError("kangaroo distance must fit in 256 bits")
    return (
        (distance >> 192) & ((1 << 64) - 1),
        (distance >> 128) & ((1 << 64) - 1),
        (distance >> 64) & ((1 << 64) - 1),
        distance & ((1 << 64) - 1),
    )


def native_herd(
    points: list[tuple[int, int] | None],
    distances: list[int],
    jumps: tuple[int, ...],
    jump_points: tuple[tuple[int, int] | None, ...],
    dp_bits: int,
    herd_tag: int,
    use_negation: bool,
):
    if _NativeHerd is None:
        return None
    if any(point is None for point in jump_points):
        raise ValueError("native kangaroo backend requires non-infinity jump points")
    return _NativeHerd(
        [_point_words(point) for point in points],
        [_distance_words(distance) for distance in distances],
        list(jumps),
        [_point_words(point) for point in jump_points],
        dp_bits,
        herd_tag,
        use_negation,
    )


def native_hit_key(words: tuple[int, int, int, int]) -> int:
    return words[0] << 192 | words[1] << 128 | words[2] << 64 | words[3]


def native_hit_storage_key(words: tuple[int, int, int, int]) -> int:
    """Return the Rust-owned DP key, already negation-normalized when enabled."""
    return native_hit_key(words)


def native_hit_distance(words: tuple[int, int, int, int]) -> int:
    return words[0] << 192 | words[1] << 128 | words[2] << 64 | words[3]


def glv_enabled() -> bool:
    return _GLV_ENABLED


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
        # libsecp256k1 already uses GLV endomorphism internally.
        return _PrivateKey(k.to_bytes(32, "big")).public_key.point()
    if _GLV_ENABLED:
        from .ec_decompose import glv_beneficial, glv_scalar_mul

        if glv_beneficial(k):
            return glv_scalar_mul(k, point)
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
