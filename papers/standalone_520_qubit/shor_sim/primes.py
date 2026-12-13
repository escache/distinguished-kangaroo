"""Prime-number utilities.

Uses :mod:`sympy` when available (as in the reference report) and otherwise
falls back to a self-contained deterministic Miller-Rabin implementation so the
package has no hard runtime dependency on SymPy.
"""

from __future__ import annotations

import random

try:  # pragma: no cover - exercised indirectly depending on environment
    from sympy import randprime as _sympy_randprime

    _HAVE_SYMPY = True
except Exception:  # pragma: no cover
    _sympy_randprime = None
    _HAVE_SYMPY = False


# Deterministic witnesses sufficient for all integers < 3.3 * 10^24.
_SMALL_PRIMES = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)


def is_prime(n: int) -> bool:
    """Return ``True`` if ``n`` is prime using deterministic Miller-Rabin."""
    if n < 2:
        return False
    for p in _SMALL_PRIMES:
        if n % p == 0:
            return n == p

    d = n - 1
    r = 0
    while d % 2 == 0:
        d //= 2
        r += 1

    for a in _SMALL_PRIMES:
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(r - 1):
            x = (x * x) % n
            if x == n - 1:
                break
        else:
            return False
    return True


def randprime(low: int, high: int, rng: random.Random | None = None) -> int:
    """Return a random prime ``p`` with ``low <= p < high``.

    Prefers :func:`sympy.randprime` when SymPy is installed (matching the
    reference implementation) but transparently falls back to a pure-Python
    rejection sampler otherwise.
    """
    if high <= low:
        raise ValueError("high must be greater than low")
    if _HAVE_SYMPY and rng is None:
        return int(_sympy_randprime(low, high))

    rng = rng or random.Random()
    low = max(low, 2)
    if high - low < 2 and not any(is_prime(n) for n in range(low, high)):
        raise ValueError(f"no prime in range [{low}, {high})")

    # Bounded rejection sampling with a deterministic scan fallback.
    for _ in range(10_000):
        candidate = rng.randrange(low, high)
        if candidate % 2 == 0:
            candidate += 1
        if candidate >= high:
            continue
        if is_prime(candidate):
            return candidate
    for candidate in range(low | 1, high, 2):
        if is_prime(candidate):
            return candidate
    raise ValueError(f"no prime found in range [{low}, {high})")
