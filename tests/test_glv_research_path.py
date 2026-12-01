"""Regression coverage for the GLV module used by reduction research."""
import random

from kangaroo_solver import glv
from kangaroo_solver.secp256k1 import G, N, P, scalar_mul


def test_endomorphism_is_on_curve_and_has_correct_eigenvalue():
    assert glv.BETA != 1 and pow(glv.BETA, 3, P) == 1
    assert glv.LAMBDA != 1 and pow(glv.LAMBDA, 3, N) == 1
    for point in (G, scalar_mul(12345)):
        mapped = glv.phi(point)
        x, y = mapped
        assert (y*y-x*x*x-7) % P == 0
        assert mapped == scalar_mul(glv.LAMBDA, point)


def test_research_split_matches_plain_at_puzzle_and_full_width():
    rng = random.Random(20260920)
    samples = [0, 1, -1, 1 << 139, (1 << 140)-1, N-1, N, N+1]
    samples += [rng.randrange(1, N) for _ in range(12)]
    for k in samples:
        a, b = glv.glv_decompose(k)
        assert (a+glv.LAMBDA*b) % N == k % N
        assert max(glv.glv_half_bits(k)) <= 128
        assert glv.glv_scalar_mul(k) == scalar_mul(k)
    point = scalar_mul(12345)
    assert glv.glv_scalar_mul((1 << 139)+17, point) == scalar_mul((1 << 139)+17, point)


def test_verifier_detects_broken_curve_constant(monkeypatch):
    assert glv.verify_glv()
    monkeypatch.setattr(glv, 'BETA', 2)
    assert not glv.verify_glv()
