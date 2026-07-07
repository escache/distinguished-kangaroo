"""
Elliptic-curve scalar decompositions for secp256k1.

1. GLV endomorphism split (libsecp256k1 scalar_split_lambda):
      k ≡ r1 + λ·r2   (mod n),  |r1|,|r2| < 2^128
   Speeds up k·G as r1·G + r2·ψ(G) where ψ(x,y) = (β·x, y).

2. ECDSA linear split (manual-nonce / Block 1 puzzle):
      w ≡ A + B·d   (mod n)   with  R = (z/s)·G + (r/s)·P

C-Theory cubic hierarchy (k = R1³ + C1·R1² + D1) lives in ctheory.py — different layer.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .secp256k1 import G, N, P, point_add, scalar_mul

# secp256k1 GLV constants (bitcoin-core/secp256k1 scalar_impl.h)
LAMBDA = 0x5363AD4CC05C30E0A5261C028812645A122E22EA20816678DF02967C1B23BD72
BETA = 0x7AE96A2B657C07106E64479EAC3434E99CF0497512F58995C1396C28719501EE

# Lattice basis (Hankerson–Menezes–Vanstone alg. 3.74)
_A1 = 0x3086D221A7D46BCDE86C90E49284EB15
_B1_POS = 0xE4437ED6010E88286F547FA90ABFE4C3
_A2 = 0x114CA50F7A8E2F3F657C1108D9D44CFD8
_B2 = _A1

# Optimized precomputed shift constants (libsecp256k1 — used when k ≈ n-scale)
G1 = 0x3086D221A7D46BCDE86C90E49284EB153DAA8A1471E8CA7FE893209A45DBB031
G2 = 0xE4437ED6010E88286F547FA90ABFE4C4221208AC9DF506C61571B4AE8AC47F71
MINUS_B1 = _B1_POS
MINUS_B2 = (
    0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFE8A280AC50774346DD765CDA83DB1562C
)
SHIFT_BITS = 384


def _div_nearest(num: int, den: int) -> int:
    if num >= 0:
        return (num + den // 2) // den
    return -((-num + den // 2) // den)


def glv_split_scalar_direct(k: int) -> tuple[int, int, int, int]:
    """
    GLV split via HMV algorithm 3.74 (exact for all k mod n).

    c1 = round(b2·k / n),  c2 = round(b1·k / n)  [b1 stored positive]
    k2 = c1·b1 − c2·b2  (mod n)
    k1 = k − k2·λ       (mod n)
    """
    k %= N
    c1 = _div_nearest(_B2 * k, N)
    c2 = _div_nearest(_B1_POS * k, N)
    r2 = (c1 * _B1_POS - c2 * _B2) % N
    r1 = (k - (LAMBDA * r2) % N) % N
    return r1, r2, c1, c2


def _mul_shift_floor(k: int, g: int, shift: int) -> int:
    """floor(k * g / 2^shift) — libsecp256k1 fast path."""
    return (k * g) >> shift


def glv_split_scalar_fast(k: int) -> tuple[int, int, int, int]:
    """libsecp256k1 scalar_split_lambda (g1/g2 precompute). Best for full-width scalars."""
    k %= N
    c1 = _mul_shift_floor(k, G1, SHIFT_BITS)
    c2 = _mul_shift_floor(k, G2, SHIFT_BITS)
    c1 = (c1 * MINUS_B1) % N
    c2 = (c2 * MINUS_B2) % N
    r2 = (c1 + c2) % N
    r1 = (k - (LAMBDA * r2) % N) % N
    return r1, r2, c1, c2


def glv_split_scalar(k: int) -> tuple[int, int, int, int]:
    """Default: direct split (robust for puzzle-sized keys < 2^135)."""
    return glv_split_scalar_direct(k)


def glv_canonical_half(x: int) -> int:
    """Return x or n-x, whichever is < 2^128 (signed-magnitude form)."""
    if x >= (1 << 128):
        return N - x
    return x


@dataclass(frozen=True)
class GLVDecomp:
    k: int
    r1: int
    r2: int
    c1: int
    c2: int
    r1_signed: int
    r2_signed: int

    @property
    def r1_bits(self) -> int:
        return max(self.r1_signed, 1).bit_length()

    @property
    def r2_bits(self) -> int:
        return max(self.r2_signed, 1).bit_length()


def glv_decompose(k: int) -> GLVDecomp:
    r1, r2, c1, c2 = glv_split_scalar(k)
    return GLVDecomp(
        k=k % N,
        r1=r1,
        r2=r2,
 c1=c1,
        c2=c2,
        r1_signed=glv_canonical_half(r1),
        r2_signed=glv_canonical_half(r2),
    )


def glv_verify_scalar(d: GLVDecomp) -> bool:
    return (d.r1 + LAMBDA * d.r2) % N == d.k % N


def apply_beta(point: tuple[int, int]) -> tuple[int, int]:
    """Point endomorphism ψ: (x, y) ↦ (β·x mod p, y)."""
    x, y = point
    return (BETA * x % P, y)


def glv_verify_point(k: int, point: tuple[int, int] = G) -> bool:
    """k·P == r1·P + r2·ψ(P) using GLV split."""
    d = glv_decompose(k)
    left = scalar_mul(k, point)
    p1 = scalar_mul(d.r1, point)
    psi_p = apply_beta(point)
    p2 = scalar_mul(d.r2, psi_p)
    right = point_add(p1, p2)
    return left == right


@dataclass(frozen=True)
class ECDSALinearDecomp:
    """w ≡ A + B·signer_key (mod n) from signature (z, r, s)."""

    w: int
    signer_key: int
    a_coeff: int  # z/s
    b_coeff: int  # r/s

    def verify(self) -> bool:
        return (self.a_coeff + self.b_coeff * self.signer_key) % N == self.w % N


def ecdsa_linear_decompose(z: int, r: int, s: int, signer_key: int) -> ECDSALinearDecomp:
    a = (z * pow(s, -1, N)) % N
    b = (r * pow(s, -1, N)) % N
    w = (a + b * signer_key) % N
    return ECDSALinearDecomp(w=w, signer_key=signer_key % N, a_coeff=a, b_coeff=b)


def shamir_double_scalar(
    k1: int,
    k2: int,
    p1: tuple[int, int],
    p2: tuple[int, int],
) -> tuple[int, int] | None:
    """
    k1·P1 + k2·P2 in one double-and-add pass (Shamir / Straus).

    Precompute: O, P2, P1, P1+P2 indexed by (b1<<1)|b2.
    """
    from .secp256k1 import scalar_mul as _mul

    k1 %= N
    k2 %= N
    if k1 == 0 and k2 == 0:
        return None
    if k1 == 0:
        return _mul(k2, p2)
    if k2 == 0:
        return _mul(k1, p1)

    p1_p2 = point_add(p1, p2)
    # index (b1<<1)|b2: 1=(0,1)->P2, 2=(1,0)->P1, 3=(1,1)->P1+P2
    pre: tuple[tuple[int, int] | None, ...] = (None, p2, p1, p1_p2)

    max_bits = max(k1.bit_length(), k2.bit_length())
    result: tuple[int, int] | None = None
    for i in range(max_bits - 1, -1, -1):
        if result is not None:
            result = point_add(result, result)
        idx = ((k1 >> i) & 1) << 1 | ((k2 >> i) & 1)
        if idx == 0:
            continue
        add = pre[idx]
        result = point_add(result, add) if result else add
    return result


def glv_scalar_mul(k: int, point: tuple[int, int] = G) -> tuple[int, int] | None:
    """
    k·P via GLV: r1·P + r2·ψ(P) using Shamir double-scalar (one pass).

    Falls back to plain scalar_mul when r2=0 or k is small.
    """
    from .secp256k1 import scalar_mul as _mul

    k %= N
    if k == 0:
        return None
    r1, r2, _, _ = glv_split_scalar(k)
    if r2 == 0:
        return _mul(r1, point)
    return shamir_double_scalar(r1, r2, point, apply_beta(point))


def glv_beneficial(k: int) -> bool:
    """True when GLV split yields two materially smaller scalars."""
    k %= N
    if k.bit_length() <= 96:
        return False
    g = glv_decompose(k)
    return g.r2_signed != 0 and g.r1_bits + g.r2_bits < k.bit_length() + 8


def compare_ctheory_vs_glv(k: int) -> dict:
    """Side-by-side: C-Theory cubic vs GLV EC decomposition."""
    from .ctheory import decompose_level1, decompose_level2

    r1_c, c1, d1 = decompose_level1(k)
    r2_c, c2, delta2 = decompose_level2(r1_c)
    g = glv_decompose(k)
    return {
        "k_bits": k.bit_length(),
        "ctheory": {
            "r1": r1_c,
            "c1": c1,
            "d1": d1,
            "r2": r2_c,
            "c2": c2,
            "delta2": delta2,
            "r1_bits": r1_c.bit_length(),
            "r2_bits": r2_c.bit_length(),
        },
        "glv": {
            "r1": g.r1,
            "r2": g.r2,
            "c1": g.c1,
            "c2": g.c2,
            "r1_signed_bits": g.r1_bits,
            "r2_signed_bits": g.r2_bits,
            "scalar_ok": glv_verify_scalar(g),
            "point_ok": glv_verify_point(k),
        },
    }
