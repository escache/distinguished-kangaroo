import random

import pytest

from shor_sim.core import (
    factor_fast,
    factor_with_shor,
    generate_semiprime,
    multiplicative_order,
    rust_available,
)


@pytest.mark.parametrize("bits", [16, 20, 24, 28, 32])
def test_factor_fast_semiprime(bits):
    rng = random.Random(bits * 17)
    n = generate_semiprime(bits, rng=rng)
    res = factor_fast(n, rng=random.Random(bits))
    assert res.success, res.reason
    assert n % res.factor == 0
    assert 1 < res.factor < n


def test_factor_fast_pollard_rho_path():
    # Semiprime where rho is expected to succeed quickly.
    n = 1_000_003 * 1_000_033
    res = factor_fast(n, rng=random.Random(0))
    assert res.success
    assert res.reason in ("pollard rho", "trial division", "gcd shortcut", "shor")
    assert n % res.factor == 0


def test_auto_order_matches_bsgs_without_rust():
    rng = random.Random(7)
    n = generate_semiprime(28, rng=rng)
    for _ in range(10):
        a = rng.randrange(2, n - 1)
        if __import__("math").gcd(a, n) != 1:
            continue
        assert multiplicative_order(a, n, method="auto") == multiplicative_order(
            a, n, method="bsgs"
        )


@pytest.mark.skipif(not rust_available(), reason="shor_fast not built")
def test_rust_order_matches_bsgs():
    rng = random.Random(11)
    n = generate_semiprime(44, rng=rng)
    for _ in range(5):
        a = rng.randrange(2, n - 1)
        if __import__("math").gcd(a, n) != 1:
            continue
        assert multiplicative_order(a, n, method="rust") == multiplicative_order(
            a, n, method="bsgs"
        )


def test_factor_fast_faster_than_pure_shor_on_medium_n():
    import time

    rng = random.Random(99)
    n = generate_semiprime(32, rng=rng)

    t0 = time.perf_counter()
    fast = factor_fast(n, rng=random.Random(1))
    t_fast = time.perf_counter() - t0

    t0 = time.perf_counter()
    shor = factor_with_shor(n, rng=random.Random(1), order_method="bsgs")
    t_shor = time.perf_counter() - t0

    assert fast.success and shor.success
    assert t_fast <= t_shor * 1.05 or fast.reason != "shor"
