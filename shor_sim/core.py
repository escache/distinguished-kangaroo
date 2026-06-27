"""Core classical Shor procedure.

Implements:

* :func:`multiplicative_order` -- classical period finding for the order of
  ``a`` modulo ``N``, with two interchangeable algorithms:

  - ``"bsgs"`` (default): baby-step / giant-step with iterative deepening,
    running in ``O(sqrt(r))`` time and memory in the order ``r``;
  - ``"brent"``: Brent cycle detection on the map ``x -> a * x mod N`` (whose
    cycle length equals ``ord_N(a)``), running in ``Theta(r)`` time;

* :func:`factor_with_shor` -- a single randomised Shor trial (classical
  pre-processing, order finding, classical post-processing); and
* :func:`generate_semiprime` -- on-the-fly semiprime generation used by the
  +1-bit-per-generation ramp.
"""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass

from .primes import randprime

ORDER_METHODS = ("bsgs", "brent")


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


def _order_brent(a: int, n: int, max_steps: int | None) -> int | None:
    """Order of ``a`` mod ``n`` via Brent cycle detection -- ``Theta(r)`` time.

    The sequence ``x_{i+1} = a * x_i mod n`` starting at ``x_0 = 1`` is a pure
    cycle whose length equals ``ord_n(a)``.
    """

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


def _order_bsgs(a: int, n: int, max_steps: int | None) -> int | None:
    """Order of ``a`` mod ``n`` via baby-step/giant-step -- ``O(sqrt(r))`` time.

    We seek the least ``r > 0`` with ``a^r == 1 (mod n)``. Writing
    ``r = i*m + j`` with ``0 <= j < m`` gives ``a^j == (a^{-m})^i``, so we tabulate
    the baby steps ``a^0 .. a^{m-1}`` and walk the giant steps ``(a^{-m})^i`` until
    a collision is found. ``m`` is grown by iterative deepening (doubling) so the
    parameter need not be guessed in advance; the dominant final pass costs
    ``O(m) = O(sqrt(r))`` modular multiplications and ``O(m)`` memory.

    Two constant-factor optimisations over the textbook form:

    * the baby-step table is **extended incrementally** across deepening passes
      rather than rebuilt from scratch, so total baby work is ``O(sqrt(r))``
      rather than twice that; and
    * the giant scan **returns on the first collision**. Because the baby phase
      already excludes every order ``< m``, the smallest ``i >= 1`` collision is
      provably ``r`` itself (any smaller ``i*m + j`` would be a positive multiple
      of ``r`` strictly below ``r``, which is impossible).

    ``max_steps`` bounds the total number of modular multiplications (returning
    ``None`` if exceeded), mirroring the cap available for the Brent variant.
    """
    a %= n
    if a == 1:  # order of 1 is 1 (for n > 1)
        return 1

    a_inv = pow(a, -1, n)  # exists since the caller guarantees gcd(a, n) == 1
    ops = 0
    baby: dict[int, int] = {1: 0}
    cur = a  # a^built, with built baby steps already tabulated (a^0 .. a^{built-1})
    built = 1
    m = 2
    while True:
        # Extend the baby table to cover a^0 .. a^{m-1}; a small order surfaces.
        while built < m:
            if cur == 1:
                return built  # a^built == 1 -> exact (least) order
            baby.setdefault(cur, built)
            cur = (cur * a) % n
            built += 1
            ops += 1
            if max_steps is not None and ops > max_steps:
                return None

        # Giant steps: scan (a^{-m})^i for i = 1, 2, ... and stop at first hit.
        factor = pow(a_inv, m, n)
        gamma = factor  # i = 1 (the i = 0 term is the trivial a^0 = 1 collision)
        i = 1
        while i <= m:
            j = baby.get(gamma)
            if j is not None:
                return i * m + j
            gamma = (gamma * factor) % n
            i += 1
            ops += 1
            if max_steps is not None and ops > max_steps:
                return None

        if m * m >= n:  # the order is always < n, so it must have been found
            return None
        m *= 2


def multiplicative_order(
    a: int, n: int, max_steps: int | None = None, method: str = "bsgs"
) -> int | None:
    """Return the multiplicative order of ``a`` modulo ``n``.

    Parameters
    ----------
    method:
        ``"bsgs"`` (default) for the ``O(sqrt(r))`` baby-step/giant-step finder,
        or ``"brent"`` for the ``Theta(r)`` cycle-detection finder.
    max_steps:
        Optional cap on the work performed (modular multiplications for BSGS,
        cycle iterations for Brent); ``None`` if the cap is exceeded.

    Returns ``None`` if ``gcd(a, n) != 1`` or if ``max_steps`` is exceeded.
    """
    if n < 2 or math.gcd(a, n) != 1:
        return None
    if method == "bsgs":
        return _order_bsgs(a, n, max_steps)
    if method == "brent":
        return _order_brent(a, n, max_steps)
    raise ValueError(f"unknown order method {method!r}; expected one of {ORDER_METHODS}")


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
    order_method: str = "bsgs",
) -> ShorResult:
    """Run a single randomised classical Shor trial against ``n``.

    Mirrors the three-step formal statement in the report: classical
    pre-processing, (classical simulation of) quantum order finding, and
    classical post-processing via ``gcd(a^{r/2} +/- 1, N)``. The order-finding
    algorithm is selectable via ``order_method`` (``"bsgs"`` or ``"brent"``).
    """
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

    r = multiplicative_order(a, n, max_steps=max_order_steps, method=order_method)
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
