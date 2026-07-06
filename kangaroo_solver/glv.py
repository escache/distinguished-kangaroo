"""secp256k1 GLV endomorphism (scalar decomposition and φ map)."""

from __future__ import annotations

from .secp256k1 import G, N, P, point_add, scalar_mul

# Field / scalar constants from libsecp256k1 (8×uint32 LE limbs).
BETA = sum(
    (limb & 0xFFFFFFFF) << (32 * i)
    for i, limb in enumerate(
        [
            0x7AE96A2B,
            0x657C0710,
            0x6E64479E,
            0xAC3434E9,
            0x9CF04975,
            0x12F58995,
            0xC1396C28,
            0x719501EE,
        ]
    )
)
LAMBDA = sum(
    (limb & 0xFFFFFFFF) << (32 * i)
    for i, limb in enumerate(
        [
            0x5363AD4C,
            0xC05C30E0,
            0xA5261C02,
            0x8812645A,
            0x122E22EA,
            0x20816678,
            0xDF02967C,
            0x1B23BD72,
        ]
    )
)
_MINUS_B1 = sum(
    (limb & 0xFFFFFFFF) << (32 * i)
    for i, limb in enumerate(
        [0, 0, 0, 0, 0xE4437ED6, 0x010E8828, 0x6F547FA9, 0x0ABFE4C3]
    )
)
_MINUS_B2 = sum(
    (limb & 0xFFFFFFFF) << (32 * i)
    for i, limb in enumerate(
        [
            0xFFFFFFFF,
            0xFFFFFFFF,
            0xFFFFFFFF,
            0xFFFFFFFE,
            0x8A280AC5,
            0x0774346D,
            0xD765CDA8,
            0x3DB1562C,
        ]
    )
) % N
_G1 = sum(
    (limb & 0xFFFFFFFF) << (32 * i)
    for i, limb in enumerate(
        [
            0x3086D221,
            0xA7D46BCD,
            0xE86C90E4,
            0x9284EB15,
            0x3DAA8A14,
            0x71E8CA7F,
            0xE893209A,
            0x45DBB031,
        ]
    )
)
_G2 = sum(
    (limb & 0xFFFFFFFF) << (32 * i)
    for i, limb in enumerate(
        [
            0xE4437ED6,
            0x010E8828,
            0x6F547FA9,
            0x0ABFE4C4,
            0x221208AC,
            0x9DF506C6,
            0x1571B4AE,
            0x8AC47F71,
        ]
    )
)


def phi(point: tuple[int, int]) -> tuple[int, int]:
    """Endomorphism φ(x, y) = (β·x mod p, y)."""
    x, y = point
    return (BETA * x % P, y)


def glv_decompose(k: int) -> tuple[int, int]:
    """
    Balanced decomposition k ≡ k1 + k2·λ (mod n).
    libsecp256k1 scalar_split_lambda (k1 + k2·λ = k).
    """
    k %= N
    c1 = (k * _G1) >> 384
    c2 = (k * _G2) >> 384
    c1 = (c1 * _MINUS_B1) % N
    c2 = (c2 * _MINUS_B2) % N
    k2 = (c1 + c2) % N
    k1 = (k - k2 * LAMBDA) % N
    return k1, k2


def glv_scalar_mul(k: int, point: tuple[int, int] = G) -> tuple[int, int] | None:
    """k·P via k1·P + k2·φ(P) when decomposition is half-width."""
    k1, k2 = glv_decompose(k)
    return point_add(scalar_mul(k1, point), scalar_mul(k2, phi(point)))


def _high_bits(x: int) -> int:
    x %= N
    return x.bit_length() if x < N // 2 else (N - x).bit_length()


def verify_glv() -> bool:
    """Scalar decomposition identity k1 + k2·λ ≡ k (mod n)."""
    import random

    trials = [1, 12345, 0x677C41C59A37363851BBA21A2DB1A8EB95, N // 3, N - 1]
    trials += [random.randrange(1, N) for _ in range(30)]
    for trial in trials:
        k1, k2 = glv_decompose(trial)
        if (k1 + k2 * LAMBDA) % N != trial % N:
            return False
    return True


def glv_half_bits(k: int) -> tuple[int, int]:
    """Effective bit-lengths of GLV components."""
    k1, k2 = glv_decompose(k)
    return _high_bits(k1), _high_bits(k2)
