"""
Exact arithmetic behind C-Theory: digit bounds, anchor tower, and cost identities.

``kangaroo_solver.ctheory`` implements the decomposition and the Tier II hunt
heuristics.  This module supplies the *provable* layer underneath it, using
exact integer arithmetic only (no floats), so that every claim in
``papers/ctheory_arithmetic.tex`` can be re-derived and machine-checked.

Three groups of results:

* **Digits** — the level-1 form ``k = R^3 + C*R^2 + D`` is a positional
  representation of ``k`` in a key-dependent radix.  ``C`` and ``D`` are
  therefore bounded a priori: ``C <= 3 + 3//R`` and ``D < R^2``.
* **Anchors** — the nested cube-root tower collapses to a single radical,
  ``S_l = floor(k ** (1 / 3**l))``, so ``S_l = floor(2 ** ((N-1) / 3**l))``
  holds exactly iff no perfect ``3**l``-th power lies in ``(2**(N-1), k]``.
* **Cost** — enumerating the tower and running one interval kangaroo per slot
  costs ``2 ** (M*(b+1)/(2b))`` group operations for a radix-``b`` tower on an
  ``M``-bit interval, against ``2 ** (M/2)`` for a single full-interval
  kangaroo.  The gap, ``M/(2b)`` bits, is both the prior information a hunt
  must supply to break even and the largest speedup it can ever obtain.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# Pollard kangaroo constant used across the repo: ops ~ 2.08 * sqrt(W).
KANGAROO_CONST = 2.08


def iroot(n: int, k: int) -> int:
    """Exact floor of the ``k``-th root of ``n >= 0`` (integer arithmetic only)."""
    if k < 1:
        raise ValueError("k must be >= 1")
    if n < 0:
        raise ValueError("n must be >= 0")
    if n < 2 or k == 1:
        return n
    x = 1 << (n.bit_length() // k + 1)
    while True:
        y = ((k - 1) * x + n // x ** (k - 1)) // k
        if y >= x:
            break
        x = y
    while x**k > n:
        x -= 1
    while (x + 1) ** k <= n:
        x += 1
    return x


# --------------------------------------------------------------------------
# Digits
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class CubicDigits:
    """One level of the tower: ``value = anchor**3 + coeff*anchor**2 + rest``."""

    value: int
    anchor: int
    coeff: int
    rest: int

    def reconstruct(self) -> int:
        a = self.anchor
        return a**3 + self.coeff * a * a + self.rest


def cubic_digits(value: int, radix_exp: int = 3) -> CubicDigits:
    """
    Split ``value`` into ``anchor**b + coeff*anchor**(b-1) + rest``.

    ``anchor = floor(value ** (1/b))``, ``coeff`` and ``rest`` are the quotient
    and remainder of ``value - anchor**b`` by ``anchor**(b-1)``.  Exact for all
    ``value >= 1``; ``value == 0`` yields the all-zero triple.
    """
    if value < 0:
        raise ValueError("value must be >= 0")
    if value == 0:
        return CubicDigits(0, 0, 0, 0)
    anchor = iroot(value, radix_exp)
    excess = value - anchor**radix_exp
    scale = anchor ** (radix_exp - 1)
    coeff, rest = divmod(excess, scale)
    return CubicDigits(value, anchor, coeff, rest)


def coeff_upper_bound(anchor: int, radix_exp: int = 3) -> int:
    """
    Largest ``coeff`` arithmetically possible for a given ``anchor``.

    ``excess = value - anchor**b`` is at most ``(anchor+1)**b - anchor**b - 1``,
    so ``coeff <= that // anchor**(b-1)``.  For ``b = 3`` this is ``3`` as soon
    as ``anchor >= 4``, and 6, 4, 4 for ``anchor`` 1, 2, 3.
    """
    if anchor < 1:
        raise ValueError("anchor must be >= 1")
    span = (anchor + 1) ** radix_exp - anchor**radix_exp - 1
    return span // anchor ** (radix_exp - 1)


def top_coeff_density(anchor: int, radix_exp: int = 3) -> float:
    """
    Fraction of the band ``[anchor**b, (anchor+1)**b)`` whose ``coeff`` is maximal.

    For ``b = 3`` and ``anchor >= 4`` the maximal coefficient is 3 and the
    density is ``(3*anchor + 1) / (3*anchor**2 + 3*anchor + 1)``, i.e. ~``1/anchor``.
    """
    if anchor < 1:
        raise ValueError("anchor must be >= 1")
    top = coeff_upper_bound(anchor, radix_exp)
    scale = anchor ** (radix_exp - 1)
    band = (anchor + 1) ** radix_exp - anchor**radix_exp
    hits = band - top * scale
    return hits / band


# --------------------------------------------------------------------------
# Anchor tower
# --------------------------------------------------------------------------


def tower_anchor(k: int, level: int, radix_exp: int = 3) -> int:
    """
    ``level``-th anchor obtained by iterating ``anchor = floor(x ** (1/b))``.

    Equal to ``floor(k ** (1 / b**level))`` by the nested-radical identity; this
    function iterates so that the identity itself stays testable.
    """
    x = k
    for _ in range(level):
        x = iroot(x, radix_exp)
    return x


def tower_anchor_closed_form(k: int, level: int, radix_exp: int = 3) -> int:
    """Single-radical form of :func:`tower_anchor`."""
    return iroot(k, radix_exp**level)


def anchor_formula(n: int, level: int, radix_exp: int = 3) -> int:
    """
    Tier-only anchor prediction ``floor(2 ** ((n-1) / b**level))``, exactly.

    Computed as the integer ``b**level``-th root of ``2**(n-1)`` rather than via
    floating point, so it stays correct for every ``n``.
    """
    return iroot(1 << (n - 1), radix_exp**level)


def anchor_break_point(n: int, level: int, radix_exp: int = 3) -> int:
    """
    Smallest ``k`` in tier ``n`` for which :func:`anchor_formula` is wrong.

    The prediction ``A`` is always a lower bound for ``floor(k ** (1/b**level))``
    on ``k >= 2**(n-1)``; it fails exactly when ``k >= (A+1) ** b**level``.
    """
    return (anchor_formula(n, level, radix_exp) + 1) ** (radix_exp**level)


def anchor_miss_fraction(n: int, level: int, radix_exp: int = 3) -> float:
    """Fraction of tier ``n`` on which the anchor formula is wrong (exact ratio)."""
    lo, hi = 1 << (n - 1), 1 << n
    brk = anchor_break_point(n, level, radix_exp)
    if brk >= hi:
        return 0.0
    return (hi - max(brk, lo)) / (hi - lo)


def anchor_value_count(n: int, level: int, radix_exp: int = 3) -> int:
    """Number of distinct anchor values attainable across tier ``n``."""
    lo, hi = 1 << (n - 1), (1 << n) - 1
    e = radix_exp**level
    return iroot(hi, e) - iroot(lo, e) + 1


def anchor_information_bits(n: int, level: int, radix_exp: int = 3) -> float:
    """Upper bound on the information an anchor can carry, in bits."""
    return math.log2(anchor_value_count(n, level, radix_exp))


# --------------------------------------------------------------------------
# Cost identities
# --------------------------------------------------------------------------


def log2_int(x: int) -> float:
    """``log2`` of an arbitrarily large positive integer without float overflow."""
    if x <= 0:
        raise ValueError("x must be > 0")
    shift = max(0, x.bit_length() - 64)
    return shift + math.log2(x >> shift)


@dataclass(frozen=True)
class SlotBudget:
    """Exhaustive-tower cost accounting for one puzzle tier.

    Every quantity is chosen to favour the tower: the tower's cost is a lower
    bound and the affordable slot count is an upper bound, so the resulting
    ``overhead_log2`` and ``required_prior_bits`` are conservative.
    """

    n: int
    radix_exp: int
    interval_bits: int
    anchor_lo: int
    anchor_hi: int
    anchor_count: int
    slot_count_log2: float
    max_slot_width_log2: float
    cheapest_slot_ops_log2: float
    tower_ops_log2: float
    plain_kangaroo_ops_log2: float
    overhead_log2: float
    affordable_slots_log2: float
    required_prior_bits: float

    def as_dict(self) -> dict[str, float | int]:
        return {
            "n": self.n,
            "radix_exp": self.radix_exp,
            "interval_bits": self.interval_bits,
            "anchor_lo": self.anchor_lo,
            "anchor_hi": self.anchor_hi,
            "anchor_count": self.anchor_count,
            "slot_count_log2": self.slot_count_log2,
            "max_slot_width_log2": self.max_slot_width_log2,
            "cheapest_slot_ops_log2": self.cheapest_slot_ops_log2,
            "tower_ops_log2": self.tower_ops_log2,
            "plain_kangaroo_ops_log2": self.plain_kangaroo_ops_log2,
            "overhead_log2": self.overhead_log2,
            "affordable_slots_log2": self.affordable_slots_log2,
            "required_prior_bits": self.required_prior_bits,
        }


def slot_budget(n: int, radix_exp: int = 3) -> SlotBudget:
    """
    Cost of covering tier ``n`` with one interval kangaroo per tower slot.

    A slot fixes ``(anchor, coeff)`` and searches the remaining digit over an
    interval of width at most ``anchor**(b-1)``.  Covering a width-``W``
    interval with slots no wider than ``w`` needs at least ``W/w`` slots at
    ``KANGAROO_CONST * sqrt(w)`` operations each, hence a floor of
    ``KANGAROO_CONST * W / sqrt(w)`` operations regardless of slot ordering.
    """
    lo, hi = 1 << (n - 1), (1 << n) - 1
    width = hi - lo + 1
    a_lo, a_hi = iroot(lo, radix_exp), iroot(hi, radix_exp)
    max_slot_width = a_hi ** (radix_exp - 1)
    min_slot_width = a_lo ** (radix_exp - 1)
    # Lower bound: widest possible slot, so the fewest possible kangaroos.
    tower = math.log2(KANGAROO_CONST) + log2_int(width) - log2_int(max_slot_width) / 2
    # Upper bound on slots a hunt may run: cheapest possible slot.
    cheapest_slot = math.log2(KANGAROO_CONST) + log2_int(min_slot_width) / 2
    plain = math.log2(KANGAROO_CONST) + (n - 1) / 2
    anchor_count = a_hi - a_lo + 1
    slot_count = log2_int(anchor_count) + math.log2(coeff_upper_bound(a_lo, radix_exp) + 1)
    return SlotBudget(
        n=n,
        radix_exp=radix_exp,
        interval_bits=n - 1,
        anchor_lo=a_lo,
        anchor_hi=a_hi,
        anchor_count=anchor_count,
        slot_count_log2=slot_count,
        max_slot_width_log2=log2_int(max_slot_width),
        cheapest_slot_ops_log2=cheapest_slot,
        tower_ops_log2=tower,
        plain_kangaroo_ops_log2=plain,
        overhead_log2=tower - plain,
        affordable_slots_log2=plain - cheapest_slot,
        required_prior_bits=slot_count - (plain - cheapest_slot),
    )


# --------------------------------------------------------------------------
# Goodness of fit
# --------------------------------------------------------------------------


def ks_uniform(sample: list[float]) -> tuple[float, float]:
    """
    Two-sided Kolmogorov-Smirnov statistic and asymptotic p-value against U[0,1).

    Used to ask whether normalised tower digits look drawn from a designed
    generator or from the uniform distribution any interval already induces.
    """
    n = len(sample)
    if n == 0:
        return 0.0, 1.0
    xs = sorted(sample)
    d = max(max((i + 1) / n - x, x - i / n) for i, x in enumerate(xs))
    lam = (n**0.5 + 0.12 + 0.11 / n**0.5) * d
    p = 2.0 * sum(
        (-1) ** (j - 1) * math.exp(-2.0 * j * j * lam * lam) for j in range(1, 101)
    )
    return d, min(1.0, max(0.0, p))


def chi_square_p(stat: float, dof: int) -> float:
    """Upper-tail probability of a chi-square statistic with ``dof`` degrees."""
    if dof < 1:
        raise ValueError("dof must be >= 1")
    if stat <= 0:
        return 1.0
    if dof % 2 == 0:
        term = math.exp(-stat / 2)
        total = term
        for i in range(1, dof // 2):
            term *= stat / (2 * i)
            total += term
        return min(1.0, total)
    z = math.sqrt(stat)
    total = math.erfc(z / math.sqrt(2))
    term = math.sqrt(2 / math.pi) * z * math.exp(-stat / 2)
    for i in range(1, (dof - 1) // 2 + 1):
        total += term
        term *= stat / (2 * i + 1)
    return min(1.0, max(0.0, total))


def tower_cost_exponent(radix_exp: int) -> float:
    """Exhaustive radix-``b`` tower cost exponent ``(b+1)/(2b)`` (units of ``M``)."""
    return (radix_exp + 1) / (2 * radix_exp)


def required_prior_exponent(radix_exp: int) -> float:
    """
    Prior information ``1/(2b)`` (units of ``M``) needed to reach kangaroo parity.

    Numerically identical to the largest speedup a perfect anchor oracle can buy.
    """
    return 1 / (2 * radix_exp)
