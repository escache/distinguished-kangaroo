import math
import random

import pytest

from shor_sim.core import (
    factor_with_shor,
    generate_semiprime,
    multiplicative_order,
)
from shor_sim.primes import is_prime


@pytest.mark.parametrize("method", ["bsgs", "kangaroo", "brent"])
def test_multiplicative_order_basic(method):
    # ord_15(2) = 4 since 2^4 = 16 = 1 mod 15.
    assert multiplicative_order(2, 15, method=method) == 4
    # ord_7(3) = 6.
    assert multiplicative_order(3, 7, method=method) == 6
    # ord_11(10) = 2 since 10^2 = 100 = 1 mod 11.
    assert multiplicative_order(10, 11, method=method) == 2


@pytest.mark.parametrize("method", ["bsgs", "kangaroo", "brent"])
def test_multiplicative_order_non_coprime(method):
    assert multiplicative_order(6, 9, method=method) is None


@pytest.mark.parametrize("method", ["bsgs", "kangaroo", "brent"])
def test_multiplicative_order_step_cap(method):
    # A tiny cap forces an early give-up on a large order.
    assert multiplicative_order(3, 7, max_steps=1, method=method) is None


def test_unknown_order_method():
    with pytest.raises(ValueError):
        multiplicative_order(2, 15, method="nope")


@pytest.mark.parametrize("method", ["bsgs", "kangaroo", "brent"])
def test_order_matches_definition_small(method):
    for n in range(3, 60, 2):
        for a in range(2, n):
            if math.gcd(a, n) != 1:
                continue
            r = multiplicative_order(a, n, method=method)
            assert r is not None
            assert pow(a, r, n) == 1
            # r is the *minimal* such exponent.
            assert all(pow(a, k, n) != 1 for k in range(1, r))


def test_order_methods_agree_on_larger_n():
    rng = random.Random(99)
    n = generate_semiprime(22, rng=rng)
    for _ in range(25):
        a = rng.randrange(2, n - 1)
        if math.gcd(a, n) != 1:
            continue
        r_bsgs = multiplicative_order(a, n, method="bsgs")
        r_kang = multiplicative_order(a, n, method="kangaroo")
        r_brent = multiplicative_order(a, n, method="brent")
        assert r_bsgs == r_kang == r_brent
        assert r_bsgs is not None and pow(a, r_bsgs, n) == 1


def test_bsgs_handles_large_order_without_full_traversal():
    # A prime modulus where ord_p(a) is large; a tight step budget that is far
    # below the order would defeat Brent's Theta(r) walk but suffices for BSGS.
    p = 2_000_003  # prime
    a = 5
    order = multiplicative_order(a, p, method="bsgs")
    assert order is not None and pow(a, order, p) == 1
    # BSGS finds it within O(sqrt(order)) work; a budget << order still succeeds.
    budget = 20_000  # >> sqrt(p) ~ 1415 but << p
    assert multiplicative_order(a, p, max_steps=budget, method="bsgs") == order
    # Brent, walking the whole cycle, is capped out by the same small budget
    # whenever the order exceeds it.
    if order > budget:
        assert multiplicative_order(a, p, max_steps=budget, method="brent") is None


@pytest.mark.parametrize("n", [15, 21, 35, 33, 77, 91, 143])
def test_factor_with_shor_finds_factor(n):
    rng = random.Random(123)
    found = False
    for _ in range(50):
        result = factor_with_shor(n, rng=rng)
        if result.success:
            assert n % result.factor == 0
            assert 1 < result.factor < n
            found = True
            break
    assert found, f"failed to factor {n}"


def test_factor_even_and_perfect_power():
    even = factor_with_shor(18)
    assert even.success and even.factor == 2 and even.classical_shortcut

    pp = factor_with_shor(9)  # 3^2
    assert pp.success and pp.factor == 3 and pp.classical_shortcut


def test_generate_semiprime_bit_length_and_compositeness():
    rng = random.Random(7)
    for bits in (8, 10, 12, 16):
        n = generate_semiprime(bits, rng=rng)
        assert n.bit_length() == bits
        assert not is_prime(n)


def test_generate_semiprime_rejects_tiny():
    with pytest.raises(ValueError):
        generate_semiprime(3)
