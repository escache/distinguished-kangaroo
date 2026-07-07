"""Tests for GLV scalar multiplication path."""

from kangaroo_solver.ec_decompose import glv_scalar_mul, glv_verify_point
from kangaroo_solver.secp256k1 import G, N, scalar_mul


def test_glv_scalar_mul_matches_plain():
    samples = [1, 42, 2**67, 2**130, 2**134 + 999, N - 1]
    for k in samples:
        assert glv_scalar_mul(k) == scalar_mul(k)
        assert glv_verify_point(k)


def test_glv_scalar_mul_arbitrary_base():
    k = 2**130 + 7
    p = scalar_mul(12345)
    assert p is not None
    assert glv_scalar_mul(k, p) == scalar_mul(k, p)
