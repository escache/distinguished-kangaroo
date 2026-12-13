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

from .primes import is_prime, randprime

ORDER_METHODS = ("auto", "bsgs", "rust", "kangaroo", "brent")
_RUST_ORDER_MIN_BITS = 40  # PyO3 overhead dominates below this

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

# ---------------------------------------------------------------------------
# Optional Rust BSGS extension (``maturin develop -m rust/shor_fast/Cargo.toml``).
# ---------------------------------------------------------------------------
_HAVE_RUST = False
_rust_order_bsgs = None
_rust_order_bsgs_big = None


def _load_rust() -> bool:
    global _HAVE_RUST, _rust_order_bsgs, _rust_order_bsgs_big
    if _rust_order_bsgs is not None or _HAVE_RUST:
        return _HAVE_RUST
    try:
        from shor_fast import order_bsgs as _ob, order_bsgs_big as _obb

        _rust_order_bsgs = _ob
        _rust_order_bsgs_big = _obb
        _HAVE_RUST = True
    except ImportError:
        _HAVE_RUST = False
    return _HAVE_RUST


def rust_available() -> bool:
    """Return whether the native ``shor_fast`` extension is importable."""
    return _load_rust()


def _resolve_order_method(n: int, method: str) -> str:
    if method != "auto":
        if method == "rust" and not _load_rust():
            raise ValueError(
                "order method 'rust' requested but shor_fast is not installed; "
                "build with: python -m maturin develop -m rust/shor_fast/Cargo.toml"
            )
        return method
    # gmpy2-accelerated Python BSGS beats the PyO3 Rust path on typical sizes.
    if _HAVE_GMPY2 and n.bit_length() >= 28:
        return "bsgs"
    if _load_rust() and n.bit_length() >= _RUST_ORDER_MIN_BITS:
        return "rust"
    return "bsgs"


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


def _order_rust(a: int, n: int, max_steps: int | None) -> int | None:
    """BSGS order finding via the native ``shor_fast`` extension."""
    if not _load_rust():
        raise RuntimeError("shor_fast is not installed")
    assert _rust_order_bsgs is not None and _rust_order_bsgs_big is not None
    if n.bit_length() <= 64 and a < 2**64 and n < 2**64:
        return _rust_order_bsgs(a, n, max_steps)
    big = _rust_order_bsgs_big(str(a), str(n), max_steps)
    return int(big) if big is not None else None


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
            if max_steps is not None and ops >= max_steps:
                return None
            _setdefault(cur, built)
            cur = cur * ag % ng
            built += 1
            ops += 1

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
            if max_steps is not None and ops >= max_steps:
                return None
            gamma = gamma * factor % ng
            i += 1
            ops += 1

        if m * m >= n:
            return None
        m *= 2


def _kangaroo_interval(
    a: int, n: int, lo: int, hi: int, budget: int | None
) -> tuple[int | None, int]:
    """Pollard kangaroo: find ``x`` in ``[lo, hi]`` with ``a^x = 1 (mod n)``.

    Tame kangaroo starts at ``a^hi`` (exponent ``hi``); wild at ``1`` (exponent
    ``0``).  Both take pseudorandom jumps ``a^j``; a collision yields
    ``x = tame_dist - wild_dist``.  Expected ``O(sqrt(hi-lo))`` jumps,
    ``O(sqrt(hi-lo))`` memory for the tame table.
    """
    if lo > hi:
        return None, 0
    width = hi - lo
    if width == 0:
        return (lo if pow(a, lo, n) == 1 else None), 0

    nj = 32
    mean_jump = max(1, int(math.sqrt(width / 2)))
    jumps = tuple(max(1, mean_jump >> (i % 8)) for i in range(nj))
    multipliers = tuple(pow(a, j, n) for j in jumps)

    def jump(pos: int, dist: int, ops: int) -> tuple[int, int, int]:
        index = pos % nj
        return (pos * multipliers[index]) % n, dist + jumps[index], ops + 1

    steps = 0
    limit = max(256, 4 * mean_jump + 200)
    table: dict[int, int] = {}

    t_pos = pow(a, hi, n)
    t_dist = hi
    for _ in range(limit):
        table[t_pos] = t_dist
        t_pos, t_dist, steps = jump(t_pos, t_dist, steps)
        if budget is not None and steps > budget:
            return None, steps

    w_pos = 1
    w_dist = 0
    for _ in range(limit * 4):
        if w_pos in table:
            x = table[w_pos] - w_dist
            if lo <= x <= hi and pow(a, x, n) == 1:
                return x, steps
        w_pos, w_dist, steps = jump(w_pos, w_dist, steps)
        if budget is not None and steps > budget:
            return None, steps
    return None, steps


def _order_kangaroo(a: int, n: int, max_steps: int | None) -> int | None:
    """Order of ``a`` mod ``n`` via Pollard kangaroo with iterative deepening.

    Searches expanding exponent intervals ``[1, 2], [3, 4], [5, 8], ...`` until
    the order is found.  Per interval the kangaroo runs in ``O(sqrt(r))`` expected
    time with a table of size ``O(sqrt(interval))`` --- typically smaller than
    BSGS at cryptographic orders because the table covers only the current
    interval, not the full ``sqrt(r)`` baby table at once.

    For small orders the first intervals terminate quickly; BSGS may be faster
    due to lower constant factors on tiny tables.
    """
    a %= n
    if a == 1:
        return 1

    ops = 0
    lo = 1
    hi = 2
    while hi < n:
        r, used = _kangaroo_interval(a, n, lo, hi, None if max_steps is None else max_steps - ops)
        ops += used
        if r is not None:
            return r
        if max_steps is not None and ops > max_steps:
            return None
        lo = hi + 1
        hi = min(hi * 2, n - 1)
        if lo > hi:
            break
    # Final sweep on the tail interval if needed.
    if lo <= n - 1:
        r, _ = _kangaroo_interval(a, n, lo, n - 1, None if max_steps is None else max(0, (max_steps or 0) - ops))
        if r is not None:
            return r
    return None


def multiplicative_order(
    a: int, n: int, max_steps: int | None = None, method: str = "auto"
) -> int | None:
    """Return the multiplicative order of ``a`` modulo ``n``.

    Parameters
    ----------
    method:
        ``"auto"`` (default) picks the fastest available backend for ``n``,
        ``"bsgs"`` for iterative-deepening baby-step/giant-step,
        ``"rust"`` for the native ``shor_fast`` BSGS kernel,
        ``"kangaroo"`` for Pollard kangaroo with iterative deepening, or
        ``"brent"`` for ``Theta(r)`` cycle detection.
    max_steps:
        Optional cap on modular multiplications / jumps; ``None`` if exceeded.

    Returns ``None`` if ``gcd(a, n) != 1`` or if ``max_steps`` is exceeded.
    """
    if n < 2 or math.gcd(a, n) != 1:
        return None
    resolved = _resolve_order_method(n, method)
    if resolved == "bsgs":
        return _order_bsgs(a, n, max_steps)
    if resolved == "rust":
        return _order_rust(a, n, max_steps)
    if resolved == "kangaroo":
        return _order_kangaroo(a, n, max_steps)
    if resolved == "brent":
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
    if n < 4:
        return None
    root = math.isqrt(n)
    if root * root == n:
        return root

    # Every composite exponent has a prime divisor, so prime exponents suffice.
    limit = n.bit_length() - 1
    sieve = bytearray(b"\x01") * (limit + 1)
    for k in range(2, limit + 1):
        if not sieve[k]:
            continue
        sieve[k * k : limit + 1 : k] = b"\x00" * len(range(k * k, limit + 1, k))
        if k == 2:
            continue
        # Integer Newton iteration starts above the root and descends to floor.
        root = 1 << ((n.bit_length() + k - 1) // k)
        while True:
            next_root = ((k - 1) * root + n // pow(root, k - 1)) // k
            if next_root >= root:
                break
            root = next_root
        if pow(root, k) == n:
            return root
    return None


_TRIAL_DIVISION_LIMIT = 1 << 12


def _trial_division(n: int) -> int | None:
    """Return a small prime factor of ``n`` via trial division, else ``None``."""
    if n < 2:
        return None
    if n % 2 == 0:
        return 2
    # Semiprimes from ``generate_semiprime`` have factors ~sqrt(n); skip the
    # expensive scan when factors cannot live in the trial range.
    if n.bit_length() > 24:
        return None
    limit = min(_TRIAL_DIVISION_LIMIT, int(math.isqrt(n)))
    f = 3
    while f <= limit:
        if n % f == 0:
            return f
        f += 2
    return None


def _pollard_rho_brent(n: int, rng: random.Random) -> int | None:
    """Brent's Pollard rho: expected ``O(sqrt(p))`` for smallest prime factor ``p``."""
    if n < 2:
        return None
    if n % 2 == 0:
        return 2

    def step(x: int, c: int) -> int:
        return (x * x + c) % n

    for _ in range(24):
        c = rng.randrange(1, n - 1)
        y = rng.randrange(0, n - 1)
        r = 1
        q = 1
        ys = y
        while r < n:
            x = ys
            for _ in range(r):
                ys = step(ys, c)
            k = 0
            while k < r and q == 1:
                ys = step(ys, c)
                q = math.gcd(abs(x - ys), n)
                k += 1
            if q > 1:
                if q < n:
                    return q
                break
            r <<= 1
    return None


def factor_fast(
    n: int,
    rng: random.Random | None = None,
    *,
    max_shor_trials: int = 32,
    order_method: str = "auto",
    max_order_steps: int | None = None,
) -> ShorResult:
    """Fastest available classical factorization path for composite ``n``.

    Tries cheap classical methods first (parity, perfect powers, trial division,
    Pollard rho), then falls back to randomized Shor simulation with the
    fastest order-finding backend (``order_method="auto"`` by default).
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

    small = _trial_division(n)
    if small is not None:
        return done(True, small, None, None, True, "trial division")

    rho = _pollard_rho_brent(n, rng)
    if rho is not None and 1 < rho < n:
        return done(True, rho, None, None, True, "pollard rho")

    for _ in range(max_shor_trials):
        res = factor_with_shor(
            n,
            rng=rng,
            max_order_steps=max_order_steps,
            order_method=order_method,
            use_pollard_rho=False,
        )
        if res.success:
            return ShorResult(
                n=n,
                success=True,
                factor=res.factor,
                base=res.base,
                order=res.order,
                elapsed=time.perf_counter() - start,
                classical_shortcut=False,
                reason="shor",
            )

    return done(False, None, None, None, False, "all methods exhausted")


def factor_with_shor(
    n: int,
    rng: random.Random | None = None,
    max_order_steps: int | None = None,
    order_method: str = "auto",
    *,
    use_pollard_rho: bool = True,
) -> ShorResult:
    """Run a single randomised classical Shor trial against ``n``.

    Mirrors the three-step formal statement in the report: classical
    pre-processing, (classical simulation of) quantum order finding, and
    classical post-processing via ``gcd(a^{r/2} +/- 1, N)``. The order-finding
    algorithm is selectable via ``order_method`` (``"auto"``, ``"bsgs"``,
    ``"rust"``, ``"kangaroo"``, or ``"brent"``).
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

    rho = _pollard_rho_brent(n, rng) if use_pollard_rho else None
    if rho is not None and 1 < rho < n:
        return done(True, rho, None, None, True, "pollard rho")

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
