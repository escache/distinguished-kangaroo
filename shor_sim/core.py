"""Core classical Shor procedure.

Implements:

* :func:`multiplicative_order` -- classical period finding for the order of
  ``a`` modulo ``N``, with two interchangeable algorithms:

  - ``"bsgs"`` (default): iterative-deepening baby-step / giant-step,
    running in ``O(sqrt(r))`` time and memory in the order ``r``, with
    incremental baby-table extension and first-collision giant-step return
    (GMP-accelerated arithmetic via gmpy2 when installed);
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

# ---------------------------------------------------------------------------
# Optional gmpy2 acceleration (GMP-backed multiprecision integers are faster
# than CPython's bignum for the tight multiply-reduce loops in BSGS/Brent).
# ---------------------------------------------------------------------------
try:
    from gmpy2 import mpz as _mpz

    _HAVE_GMPY2 = True
except ImportError:  # pragma: no cover
    _mpz = None  # type: ignore[assignment]
    _HAVE_GMPY2 = False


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
    # Use GMP arithmetic for the hot multiply-reduce loop when available and the
    # modulus is large enough (> 32 bits) for GMP to beat Python's fast-int path.
    if _HAVE_GMPY2 and n.bit_length() > 32:
        a = _mpz(a)
        n = _mpz(n)

    power = lam = 1
    tortoise = a.__class__(1)
    hare = a % n
    steps = 0
    while tortoise != hare:
        if power == lam:
            tortoise = hare
            power *= 2
            lam = 0
        hare = a * hare % n
        lam += 1
        steps += 1
        if max_steps is not None and steps > max_steps:
            return None
    return lam


def _order_bsgs(a: int, n: int, max_steps: int | None) -> int | None:
    """Order of ``a`` mod ``n`` via iterative-deepening baby-step/giant-step.

    We seek the least ``r > 0`` with ``a^r ≡ 1 (mod n)``. Writing
    ``r = i*m + j`` with ``0 <= j < m`` gives ``a^j = (a^{-m})^i``. The table
    of baby steps ``{a^j: j}`` is extended incrementally across doubling levels
    (never rebuilt), so total baby-step work is ``O(sqrt(r))``. The giant scan
    returns on the first collision (provably the exact order, since all orders
    ``< m`` are already excluded by the baby phase). Both loops run with GMP
    arithmetic (gmpy2) when available.

    ``max_steps`` caps total modular multiplications; returns ``None`` if exceeded.
    """
    a %= n
    if a == 1:
        return 1

    # GMP-accelerated arithmetic: beneficial once n exceeds one Python int
    # "digit" (30 bits); below ~32 bits the mpz call overhead outweighs the
    # arithmetic gain so we keep native Python ints there.
    if _HAVE_GMPY2 and n.bit_length() > 32:
        ag, ng = _mpz(a), _mpz(n)
    else:
        ag, ng = a, n

    a_inv = pow(a, -1, n)
    ops = 0
    # Use the same type as `ag` for the sentinel 1 so dict equality works
    # without a type mismatch (mpz == mpz is faster than mpz == int).
    one = ag.__class__(1)
    baby: dict = {one: 0}
    cur = ag
    built = 1
    m = 2

    # Bind frequently used names to locals to avoid repeated attribute lookups.
    _setdefault = baby.setdefault
    _get = baby.get

    while True:
        # Extend baby table to a^0 .. a^{m-1}; catch small orders.
        while built < m:
            if cur == one:
                return built
            _setdefault(cur, built)
            cur = cur * ag % ng
            built += 1
            ops += 1
            if max_steps is not None and ops > max_steps:
                return None

        # Giant scan: first collision is provably the exact order.
        if _HAVE_GMPY2:
            factor = _mpz(pow(a_inv, m, n))
        else:
            factor = pow(a_inv, m, n)
        gamma = factor
        i = 1
        while i <= m:
            j = _get(gamma)
            if j is not None:
                return i * m + j
            gamma = gamma * factor % ng
            i += 1
            ops += 1
            if max_steps is not None and ops > max_steps:
                return None

        if m * m >= n:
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
