"""Core classical Shor procedure.

Implements:

* :func:`multiplicative_order` -- Brent cycle-detection period finding for the
  map ``x -> a * x mod N`` (whose cycle length starting from ``1`` equals the
  multiplicative order of ``a`` modulo ``N``);
* :func:`factor_with_shor` -- a single randomised Shor trial (classical
  pre-processing, order finding, classical post-processing); and
* :func:`generate_semiprime` -- on-the-fly semiprime generation used by the
  +1-bit-per-generation ramp.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .primes import randprime


@dataclass(frozen=True)
class ShorResult:
    """Outcome of a single classical Shor trial."""

    n: int
    success: bool
    factor: int | None
    base: int | None
    order: int | None
    elapsed: float
    classical_shortcut: bool = False
    reason: str = ""


def multiplicative_order(
    a: int, n: int, max_steps: int | None = None
) -> int | None:
    """Return the multiplicative order of ``a`` modulo ``n`` via Brent's algorithm.

    The sequence ``x_{i+1} = a * x_i mod n`` starting at ``x_0 = 1`` is a pure
    cycle whose length equals ``ord_n(a)``. Brent's cycle-detection finds that
    length in ``Theta(order)`` steps -- the exponential classical bottleneck the
    report discusses.

    Returns ``None`` if ``gcd(a, n) != 1`` or if ``max_steps`` is exceeded.
    """
    if math.gcd(a, n) != 1:
        return None

    def f(x: int) -> int:
        return (a * x) % n

    power = lam = 1
    tortoise = 1
    hare = f(1)
    steps = 0
    while tortoise != hare:
        if power == lam:
            tortoise = hare
            power *= 2
            lam = 0
        hare = f(hare)
        lam += 1
        steps += 1
        if max_steps is not None and steps > max_steps:
            return None
    return lam


def generate_semiprime(
    bit_length: int, rng: random.Random | None = None
) -> int:
    """Generate a semiprime ``N = p * q`` with approximately ``bit_length`` bits.

    The two prime factors each have roughly half the target bit length, matching
    the report's ``sympy.randprime`` based construction.
    """
    if bit_length < 4:
        raise ValueError("bit_length must be at least 4 to form a semiprime")
    rng = rng or random.Random()

    half = bit_length // 2
    for _ in range(200):
        p = randprime(1 << (half - 1), 1 << half, rng)
        q_low = 1 << (bit_length - half - 1)
        q_high = 1 << (bit_length - half)
        q = randprime(q_low, q_high, rng)
        n = p * q
        if p != q and n.bit_length() == bit_length:
            return n
    # Relaxed fallback: accept any distinct prime product near the target size.
    p = randprime(1 << (half - 1), 1 << half, rng)
    q = randprime(1 << (half - 1), 1 << half, rng)
    while q == p:
        q = randprime(1 << (half - 1), 1 << half, rng)
    return p * q


def _is_perfect_power(n: int) -> int | None:
    """Return a base ``b`` if ``n = b**k`` for some ``k >= 2``, else ``None``."""
    for k in range(2, n.bit_length() + 1):
        root = round(n ** (1.0 / k))
        for candidate in (root - 1, root, root + 1):
            if candidate >= 2 and candidate**k == n:
                return candidate
    return None


def factor_with_shor(
    n: int,
    rng: random.Random | None = None,
    max_order_steps: int | None = None,
) -> ShorResult:
    """Run a single randomised classical Shor trial against ``n``.

    Mirrors the three-step formal statement in the report: classical
    pre-processing, (classical simulation of) quantum order finding, and
    classical post-processing via ``gcd(a^{r/2} +/- 1, N)``.
    """
    import time

    rng = rng or random.Random()
    start = time.perf_counter()

    def done(success, factor, base, order, classical, reason):
        return ShorResult(
            n=n,
            success=success,
            factor=factor,
            base=base,
            order=order,
            elapsed=time.perf_counter() - start,
            classical_shortcut=classical,
            reason=reason,
        )

    if n < 2:
        return done(False, None, None, None, False, "n < 2")
    if n % 2 == 0:
        return done(True, 2, None, None, True, "even")

    base = _is_perfect_power(n)
    if base is not None:
        return done(True, base, None, None, True, "perfect power")

    a = rng.randrange(2, n - 1)
    d = math.gcd(a, n)
    if d > 1:
        return done(True, d, a, None, True, "gcd shortcut")

    r = multiplicative_order(a, n, max_steps=max_order_steps)
    if r is None:
        return done(False, None, a, None, False, "order finding failed/capped")
    if r % 2 != 0:
        return done(False, None, a, r, False, "odd order")

    x = pow(a, r // 2, n)
    if x == n - 1:
        return done(False, None, a, r, False, "a^(r/2) == -1 mod n")

    for candidate in (math.gcd(x - 1, n), math.gcd(x + 1, n)):
        if 1 < candidate < n:
            return done(True, candidate, a, r, False, "factor via gcd")

    return done(False, None, a, r, False, "trivial gcd")
