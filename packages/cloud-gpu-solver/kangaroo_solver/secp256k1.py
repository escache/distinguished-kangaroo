"""secp256k1 curve arithmetic for Pollard's kangaroo."""

from __future__ import annotations

P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
GX = 0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
GY = 0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8
G = (GX, GY)


def mod_inv(a: int, m: int = P) -> int:
    return pow(a, -1, m)


def is_valid_x(x: int) -> bool:
    if x <= 0 or x >= P:
        return False
    return pow(x * x * x + 7, (P - 1) // 2, P) == 1


def lift_x(x: int, prefer_even_y: bool | None = None) -> tuple[int, int]:
    y_sq = (pow(x, 3, P) + 7) % P
    y = pow(y_sq, (P + 1) // 4, P)
    if prefer_even_y is None:
        return (x, y)
    if (y % 2 == 0) != prefer_even_y:
        y = (-y) % P
    return (x, y)


def point_add(a: tuple[int, int] | None, b: tuple[int, int] | None) -> tuple[int, int] | None:
    if a is None:
        return b
    if b is None:
        return a
    x1, y1 = a
    x2, y2 = b
    if x1 == x2 and (y1 + y2) % P == 0:
        return None
    if a != b:
        lam = ((y2 - y1) * mod_inv(x2 - x1)) % P
    else:
        lam = ((3 * x1 * x1) * mod_inv(2 * y1)) % P
    x3 = (lam * lam - x1 - x2) % P
    y3 = (lam * (x1 - x3) - y1) % P
    return (x3, y3)


def scalar_mul(k: int, point: tuple[int, int] = G) -> tuple[int, int] | None:
    k %= N
    if k == 0:
        return None
    result: tuple[int, int] | None = None
    addend = point
    while k:
        if k & 1:
            result = point_add(result, addend)
        addend = point_add(addend, addend)
        k >>= 1
    return result


def decompress_pubkey(pub_hex: str) -> tuple[int, int]:
    pub = pub_hex.lower().removeprefix("0x")
    prefix = pub[:2]
    x = int(pub[2:66], 16)
    even = prefix == "02"
    return lift_x(x, prefer_even_y=even)


def compress_pubkey(point: tuple[int, int]) -> str:
    x, y = point
    prefix = "02" if y % 2 == 0 else "03"
    return prefix + format(x, "064x")


# Alias for ad-hoc scripts that import `compress` (use compress_pubkey in new code).
compress = compress_pubkey


def recover_private_key(k1: int, tame_dist: int, wild_dist: int) -> int:
    """JeanLucPons Kangaroo: k = k1 + tame.dist - wild.dist (mod n)."""
    return (k1 + tame_dist - wild_dist) % N


def verify_private_key(d: int, target_pubkey: str) -> bool:
    q = decompress_pubkey(target_pubkey)
    computed = scalar_mul(d)
    return computed == q
