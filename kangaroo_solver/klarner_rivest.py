"""
Klarner–Rivest growth-rate bounds (STAN-CS-72-263) applied to candidate enumeration.

Reference
---------
D. A. Klarner and R. L. Rivest, *A Procedure for Improving the Upper Bound for the
Number of n-Ominoes*, STAN-CS-72-263, Stanford University, 1972.

The paper bounds θ = lim t(n)^(1/n) for a combinatorially grown family by

  1. encoding every object injectively as a sequence of weighted building blocks
     ("twigs"), which turns the count into the *diagonal* coefficient f(n,n) of a
     rational double power series F(x,y) = Q(x,y)/P(x,y) (§2), and
  2. bounding lim inf f(n,n)^(1/n) by the reciprocal of the smallest positive real
     root of R(z) = Res_s(s^v·P(s, z/s), ∂/∂s) — the discriminant route of §3,
     computed there via Sylvester's determinant (eq. 11–12), and
  3. refining the block set along a chain of minimal cuts C₁ ⊲ C₂ ⊲ ⋯, which yields a
     *monotonically decreasing* sequence of valid upper bounds (§4, Table 1:
     4.83 → 4.65 for polyominoes).

Transfer to this repo
---------------------
The same three steps bound the growth rate of a *candidate set* defined by local
constraints: a candidate key (or C-Theory digit tuple) is grown symbol by symbol, and
"admissible w-symbol window" plays the role of an L-context. Learning the admissible
windows from the solved-key corpus gives a subshift of finite type whose per-symbol
growth rate θ_w is an upper bound on the growth rate of the true family, and widening
the window (w → w+1) is exactly a cut refinement: θ_1 ≥ θ_2 ≥ ⋯ ≥ θ.

θ_w converts directly into search cost: a candidate stream of length L over a model with
growth rate θ_w spans L·log₂(θ_w) bits instead of L·log₂(|alphabet|) bits.

Everything here is analysis-only: no GPU export path or solver behaviour depends on it.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Iterable, Mapping, Sequence

import numpy as np

from .ctheory import decompose_extended
from .puzzle_db import load_puzzles

# ---------------------------------------------------------------------------
# Exact integer polynomial helpers (coefficients low → high degree)
# ---------------------------------------------------------------------------

IntPoly = tuple[int, ...]
BiPoly = Mapping[tuple[int, int], int]  # (i, j) -> coefficient of x^i·y^j


def poly_trim(coeffs: Sequence[int]) -> IntPoly:
    out = list(coeffs)
    while out and out[-1] == 0:
        out.pop()
    return tuple(out)


def poly_eval(coeffs: Sequence[int], z: int) -> int:
    acc = 0
    for c in reversed(coeffs):
        acc = acc * z + c
    return acc


def poly_degree(coeffs: Sequence[int]) -> int:
    p = poly_trim(coeffs)
    return len(p) - 1 if p else -1


def _det_fraction(matrix: list[list[Fraction]]) -> Fraction:
    """Exact determinant by Gaussian elimination over Q."""
    n = len(matrix)
    m = [row[:] for row in matrix]
    det = Fraction(1)
    for col in range(n):
        pivot = next((r for r in range(col, n) if m[r][col] != 0), None)
        if pivot is None:
            return Fraction(0)
        if pivot != col:
            m[col], m[pivot] = m[pivot], m[col]
            det = -det
        det *= m[col][col]
        inv = Fraction(1) / m[col][col]
        for r in range(col + 1, n):
            factor = m[r][col] * inv
            if factor == 0:
                continue
            for c in range(col, n):
                m[r][c] -= factor * m[col][c]
    return det


def _interpolate(points: Sequence[tuple[int, Fraction]]) -> IntPoly:
    """Lagrange interpolation over Q; result must have integer coefficients."""
    acc = [Fraction(0)] * len(points)
    for i, (xi, yi) in enumerate(points):
        basis = [Fraction(1)]
        denom = Fraction(1)
        for j, (xj, _) in enumerate(points):
            if i == j:
                continue
            denom *= Fraction(xi - xj)
            shifted = [Fraction(0)] + basis
            basis = [a - Fraction(xj) * b for a, b in zip(shifted, basis + [Fraction(0)])]
        scale = yi / denom
        for k, c in enumerate(basis):
            acc[k] += c * scale
    coeffs = []
    for c in acc:
        if c.denominator != 1:
            raise ArithmeticError("interpolated polynomial is not integral")
        coeffs.append(int(c))
    return poly_trim(coeffs)


def _sylvester_det_at(a: Sequence[IntPoly], b: Sequence[IntPoly], z: int) -> Fraction:
    """
    det of the Sylvester matrix of a(s), b(s) with coefficients evaluated at z.

    The matrix is built from the *formal* degrees in s, so that the value is the
    resultant polynomial evaluated at z even where a leading coefficient vanishes.
    """
    av = [poly_eval(c, z) for c in a]
    bv = [poly_eval(c, z) for c in b]
    da, db = len(av) - 1, len(bv) - 1
    if da < 0 or db < 0:
        return Fraction(0)
    size = da + db
    if size == 0:
        return Fraction(1)
    rows: list[list[Fraction]] = []
    for shift in range(db):
        row = [Fraction(0)] * size
        for i, c in enumerate(reversed(av)):
            row[shift + i] = Fraction(c)
        rows.append(row)
    for shift in range(da):
        row = [Fraction(0)] * size
        for i, c in enumerate(reversed(bv)):
            row[shift + i] = Fraction(c)
        rows.append(row)
    return _det_fraction(rows)


def resultant_in_z(a: Sequence[IntPoly], b: Sequence[IntPoly]) -> IntPoly:
    """
    Res_s(a, b) as a polynomial in z, where a, b are polynomials in s whose
    coefficients (index = degree in s) are integer polynomials in z.
    """
    da, db = len(a) - 1, len(b) - 1
    max_dz = max([poly_degree(c) for c in list(a) + list(b)] + [0])
    bound = max((da + db) * max_dz, 0)
    points = [(z, _sylvester_det_at(a, b, z)) for z in range(bound + 1)]
    return _interpolate(points)


# ---------------------------------------------------------------------------
# §3: diagonal of a rational double power series
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DiagonalBound:
    """Upper bound on lim inf f(n,n)^(1/n) for F(x,y) = Q/P."""

    bound: float
    z_star: float
    candidates: tuple[float, ...]
    r_degree: int
    ceiling: float | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "bound": self.bound,
            "z_star": self.z_star,
            "candidates": list(self.candidates),
            "r_degree": self.r_degree,
            "ceiling": self.ceiling,
        }


def denominator_in_s(p: BiPoly) -> tuple[list[IntPoly], int]:
    """
    G(s, z) = s^v · P(s, z/s) as a polynomial in s over Z[z], where v = max degree of y.

    Returns (coefficients indexed by degree in s, v).
    """
    if not p:
        raise ValueError("empty denominator")
    v = max(j for (_, j) in p)
    max_s = max(i - j + v for (i, j) in p)
    acc: list[list[int]] = [[] for _ in range(max_s + 1)]
    for (i, j), c in p.items():
        if c == 0:
            continue
        s_deg = i - j + v
        if s_deg < 0:
            raise ValueError("unexpected negative power of s")
        col = acc[s_deg]
        while len(col) <= j:
            col.append(0)
        col[j] += c
    return [poly_trim(col) for col in acc], v


def diagonal_growth_bound(p: BiPoly, *, ceiling: float | None = None) -> DiagonalBound:
    """
    Klarner–Rivest §3 bound for the diagonal of Q(x,y)/P(x,y).

    The singularities of the diagonal series lie among the roots of
    R(z) = Res_s(G, ∂G/∂s) with G(s,z) = s^v·P(s, z/s) (paper eq. 10–12, where the
    same quantity is obtained from Sylvester's determinant). The reciprocal of the
    smallest positive real root is therefore a valid upper bound on the growth rate.

    ``ceiling`` implements the paper's spurious-root filter (§4: the root 7.005 for
    C₁₀ is discarded because the bound sequence must decrease); when given, the
    largest candidate ≤ ceiling is returned.
    """
    g, _ = denominator_in_s(p)
    dg = [tuple(c * k for c in coeff) for k, coeff in enumerate(g)][1:]
    dg = [poly_trim(c) for c in dg]
    if not poly_trim([c for col in dg for c in col]):
        raise ValueError("denominator does not depend on s")
    r = resultant_in_z(g, dg)
    if not r:
        raise ArithmeticError("resultant vanishes identically (repeated roots)")

    scale = max(abs(c) for c in r)
    float_coeffs = [c / scale for c in reversed(r)]
    roots = np.roots(float_coeffs) if len(float_coeffs) > 1 else np.array([])
    positive = sorted(
        float(z.real)
        for z in roots
        if abs(z.imag) < 1e-9 * max(1.0, abs(z.real)) and z.real > 1e-12
    )
    if not positive:
        raise ArithmeticError("no positive real root of R(z)")

    candidates = tuple(1.0 / z for z in positive)
    chosen = candidates[0]
    if ceiling is not None:
        eligible = [c for c in candidates if c <= ceiling + 1e-9]
        if eligible:
            chosen = max(eligible)
    z_star = 1.0 / chosen
    return DiagonalBound(
        bound=chosen,
        z_star=z_star,
        candidates=candidates,
        r_degree=poly_degree(r),
        ceiling=ceiling,
    )


# ---------------------------------------------------------------------------
# §2: weighted building blocks ("twigs")
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Block:
    """A building block of weight x^cost·y^span, available in ``multiplicity`` shapes."""

    label: str
    cost: int
    span: int
    multiplicity: int = 1


#: Eden's building blocks: Σ w = y(1+x)³ — paper's θ ≤ 6.75 (§1, eq. 3–4).
EDEN_BLOCKS: tuple[Block, ...] = (
    Block("E0", 0, 1, 1),
    Block("E1", 1, 1, 3),
    Block("E2", 2, 1, 3),
    Block("E3", 3, 1, 1),
)

#: The L twigs of §2 with the paper's weights: y, xy, x²y, xy, x²y.
TWIG_L_BLOCKS: tuple[Block, ...] = (
    Block("L1", 0, 1, 1),
    Block("L2/L4", 1, 1, 2),
    Block("L3/L5", 2, 1, 2),
)


def blocks_denominator(blocks: Iterable[Block]) -> dict[tuple[int, int], int]:
    """P(x,y) = 1 − Σ multiplicity·x^cost·y^span for free sequences of blocks."""
    p: dict[tuple[int, int], int] = {(0, 0): 1}
    for b in blocks:
        key = (b.cost, b.span)
        p[key] = p.get(key, 0) - b.multiplicity
    return {k: v for k, v in p.items() if v}


def blocks_diagonal_bound(
    blocks: Iterable[Block], *, ceiling: float | None = None
) -> DiagonalBound:
    """Growth-rate bound for objects encoded as free sequences of weighted blocks."""
    return diagonal_growth_bound(blocks_denominator(blocks), ceiling=ceiling)


def polyomino_reference_bounds() -> dict[str, float]:
    """Reproduce the paper's two closed-form bounds (θ ≤ 6.75 and θ ≤ 2+2√2)."""
    return {
        "eden": blocks_diagonal_bound(EDEN_BLOCKS).bound,
        "twigs_L": blocks_diagonal_bound(TWIG_L_BLOCKS).bound,
    }


# ---------------------------------------------------------------------------
# Cut refinement over locally constrained streams
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class WindowModel:
    """
    Subshift of finite type: streams whose every ``width``-symbol window is admissible.

    ``width = 1`` is the coarsest cut (alphabet only); increasing the width refines the
    cut, so the growth rates are monotonically non-increasing.
    """

    width: int
    alphabet: tuple[int, ...]
    windows: frozenset[tuple[int, ...]]

    @property
    def states(self) -> tuple[tuple[int, ...], ...]:
        if self.width == 1:
            return ((),)
        return tuple(sorted({w[1:] for w in self.windows} | {w[:-1] for w in self.windows}))

    def transfer_matrix(self) -> np.ndarray:
        states = self.states
        index = {s: i for i, s in enumerate(states)}
        m = np.zeros((len(states), len(states)), dtype=float)
        for w in self.windows:
            src, dst = w[:-1], w[1:]
            if src in index and dst in index:
                m[index[src], index[dst]] += 1.0
        return m

    def growth_rate(self) -> float:
        """Per-symbol growth rate = spectral radius of the transfer matrix."""
        if self.width == 1:
            return float(len({w[0] for w in self.windows}))
        m = self.transfer_matrix()
        if m.size == 0:
            return 0.0
        eig = np.linalg.eigvals(m)
        return float(max(abs(eig))) if len(eig) else 0.0

    def admits(self, stream: Sequence[int]) -> bool:
        if len(stream) < self.width:
            return True
        return all(
            tuple(stream[i : i + self.width]) in self.windows
            for i in range(len(stream) - self.width + 1)
        )

    def as_dict(self) -> dict[str, object]:
        return {
            "width": self.width,
            "alphabet": list(self.alphabet),
            "windows": len(self.windows),
            "states": len(self.states),
            "growth_rate": self.growth_rate(),
        }


def learn_window_model(streams: Iterable[Sequence[int]], width: int) -> WindowModel:
    """Collect every ``width``-symbol window observed in the given streams."""
    if width < 1:
        raise ValueError("width must be ≥ 1")
    windows: set[tuple[int, ...]] = set()
    alphabet: set[int] = set()
    for stream in streams:
        alphabet.update(stream)
        for i in range(len(stream) - width + 1):
            windows.add(tuple(stream[i : i + width]))
    return WindowModel(width=width, alphabet=tuple(sorted(alphabet)), windows=frozenset(windows))


@dataclass(frozen=True)
class CutRefinement:
    """A monotone chain of growth-rate bounds θ_1 ≥ θ_2 ≥ ⋯ (paper §4, Table 1)."""

    widths: tuple[int, ...]
    bounds: tuple[float, ...]
    models: tuple[WindowModel, ...] = field(repr=False, default=())

    @property
    def monotone(self) -> bool:
        return all(a >= b - 1e-9 for a, b in zip(self.bounds, self.bounds[1:]))

    def as_dict(self) -> dict[str, object]:
        return {
            "widths": list(self.widths),
            "bounds": list(self.bounds),
            "monotone": self.monotone,
            "models": [m.as_dict() for m in self.models],
        }


@dataclass(frozen=True)
class LayeredWindowModel:
    """
    Cut of a fixed-length heterogeneous stream: admissible windows *per position*.

    The C-Theory coefficient tower (C₁, C₂, γ₃…γ₈) is not shift invariant — each
    position is a different cubic level with its own alphabet — so the cut is indexed by
    position: ``blocks[i]`` holds the admissible ``width``-tuples starting at position i.
    ``width = 1`` is the coarsest cut (per-level alphabets); wider windows can only
    remove tuples, so ``admissible_count`` is non-increasing in the width.
    """

    width: int
    length: int
    blocks: tuple[frozenset[tuple[int, ...]], ...]

    def admissible_count(self) -> int:
        """Number of full-length streams admitted, counted exactly over the layered DAG."""
        if self.width == 1:
            total = 1
            for block in self.blocks:
                total *= len({b[0] for b in block})
            return total
        # DP over prefixes; state = the last (width-1) symbols.
        counts: dict[tuple[int, ...], int] = {}
        for block in self.blocks[0]:
            key = block[1:]
            counts[key] = counts.get(key, 0) + 1
        for pos in range(1, len(self.blocks)):
            nxt: dict[tuple[int, ...], int] = {}
            allowed = self.blocks[pos]
            for state, n in counts.items():
                for block in allowed:
                    if block[:-1] == state:
                        key = block[1:]
                        nxt[key] = nxt.get(key, 0) + n
            counts = nxt
            if not counts:
                return 0
        return sum(counts.values())

    def admits(self, stream: Sequence[int]) -> bool:
        if len(stream) != self.length:
            raise ValueError("stream length does not match the model")
        return all(
            tuple(stream[i : i + self.width]) in block for i, block in enumerate(self.blocks)
        )

    def as_dict(self) -> dict[str, object]:
        count = self.admissible_count()
        return {
            "width": self.width,
            "length": self.length,
            "blocks": [len(b) for b in self.blocks],
            "admissible_count": count,
            "bits": round(math.log2(count), 2) if count else None,
        }


def learn_layered_model(streams: Sequence[Sequence[int]], width: int) -> LayeredWindowModel:
    """Collect the admissible ``width``-windows at every position of fixed-length streams."""
    if width < 1:
        raise ValueError("width must be ≥ 1")
    if not streams:
        raise ValueError("no streams")
    length = len(streams[0])
    if any(len(s) != length for s in streams):
        raise ValueError("layered cuts require streams of equal length")
    if width > length:
        raise ValueError("width exceeds stream length")
    blocks: list[set[tuple[int, ...]]] = [set() for _ in range(length - width + 1)]
    for stream in streams:
        for i in range(length - width + 1):
            blocks[i].add(tuple(stream[i : i + width]))
    return LayeredWindowModel(
        width=width, length=length, blocks=tuple(frozenset(b) for b in blocks)
    )


def margin_alphabet_cut(streams: Sequence[Sequence[int]], margin: int) -> LayeredWindowModel:
    """
    Width-1 layered cut widened by ``margin``: position i admits [0, max_observed+margin].

    The observed per-level alphabets are not closed under leave-one-out (a coefficient
    value seen in exactly one solved key disappears when that key is held out), so a
    usable cut needs head-room. The smallest margin that keeps every held-out key
    admissible is the tightest defensible cut of this family.
    """
    if margin < 0:
        raise ValueError("margin must be ≥ 0")
    length = len(streams[0])
    blocks = []
    for i in range(length):
        hi = max(s[i] for s in streams) + margin
        blocks.append(frozenset((v,) for v in range(hi + 1)))
    return LayeredWindowModel(width=1, length=length, blocks=tuple(blocks))


def refine_layered_cuts(
    streams: Sequence[Sequence[int]], widths: Sequence[int] = (1, 2, 3)
) -> tuple[LayeredWindowModel, ...]:
    """Learn one layered cut per width (increasing = refining)."""
    return tuple(learn_layered_model(streams, w) for w in sorted(widths))


def refine_cuts(
    streams: Sequence[Sequence[int]], widths: Sequence[int] = (1, 2, 3, 4)
) -> CutRefinement:
    """Learn one window model per width and return the (non-increasing) bound chain."""
    models = tuple(learn_window_model(streams, w) for w in sorted(widths))
    raw = [m.growth_rate() for m in models]
    # Enforce the paper's monotonicity: a wider cut can only remove sequences.
    bounds: list[float] = []
    for value in raw:
        bounds.append(value if not bounds else min(value, bounds[-1]))
    return CutRefinement(
        widths=tuple(m.width for m in models), bounds=tuple(bounds), models=models
    )


# ---------------------------------------------------------------------------
# C-Theory application
# ---------------------------------------------------------------------------

#: C-Theory digit streams: coefficient tower (coarse) and the raw key bits (fine).
DIGIT_KEYS: tuple[str, ...] = ("c1", "c2", "g3", "g4", "g5", "g6", "g7", "g8")


def solved_keys(min_n: int = 1) -> list[tuple[int, int]]:
    """(n, k) for every solved puzzle with a known private key, ascending in n."""
    out = []
    for p in load_puzzles():
        if p.private_key and p.number >= min_n:
            out.append((p.number, int(p.private_key, 16)))
    return sorted(out)


def digit_tower_stream(k: int) -> tuple[int, ...]:
    """The γ/C coefficient tower of k as a digit stream (level 1 → level 8)."""
    d = decompose_extended(k, max_level=8)
    return tuple(int(d[name]) for name in DIGIT_KEYS)


def bit_stream(k: int, n: int) -> tuple[int, ...]:
    """The n-bit big-endian binary expansion of k (leading 1 included)."""
    bits = bin(k)[2:]
    return tuple(int(c) for c in bits.rjust(n, "0"))


def digit_alphabet_stats(min_n: int = 1) -> dict[str, dict[str, object]]:
    """Observed value distribution of each coefficient in the tower."""
    stats: dict[str, Counter[int]] = {name: Counter() for name in DIGIT_KEYS}
    for _, k in solved_keys(min_n):
        d = decompose_extended(k, max_level=8)
        for name in DIGIT_KEYS:
            stats[name][int(d[name])] += 1
    return {
        name: {
            "values": sorted(counter),
            "counts": {str(v): c for v, c in sorted(counter.items())},
            "distinct": len(counter),
        }
        for name, counter in stats.items()
    }


def keyspace_bits(length: int, growth_rate: float) -> float:
    """log₂ of the number of streams of ``length`` symbols admitted at ``growth_rate``."""
    if growth_rate <= 0:
        return 0.0
    return length * math.log2(growth_rate)


def kangaroo_bits(space_bits: float) -> float:
    """log₂ of the Pollard-kangaroo group operations for a space of ``space_bits``."""
    return space_bits / 2.0 + math.log2(2.08)


@dataclass(frozen=True)
class LooResult:
    """Leave-one-out admissibility of held-out solved keys under a window model."""

    width: int
    tested: int
    admitted: int

    @property
    def coverage_pct(self) -> float:
        return round(100.0 * self.admitted / self.tested, 1) if self.tested else 0.0

    def as_dict(self) -> dict[str, object]:
        return {
            "width": self.width,
            "tested": self.tested,
            "admitted": self.admitted,
            "coverage_pct": self.coverage_pct,
        }


def loo_window_coverage(streams: Sequence[Sequence[int]], width: int) -> LooResult:
    """
    Refit the shift-invariant window model without each stream; test if it survives.

    A cut refinement is only *sound* for unsolved keys if the held-out solved keys
    remain admissible; low coverage means the narrow model is overfitted, exactly the
    failure mode recorded for the deprecated Wrapped-CT window in this repo.
    """
    admitted = 0
    for i in range(len(streams)):
        rest = [s for j, s in enumerate(streams) if j != i]
        if learn_window_model(rest, width).admits(streams[i]):
            admitted += 1
    return LooResult(width=width, tested=len(streams), admitted=admitted)


def loo_layered_coverage(streams: Sequence[Sequence[int]], width: int) -> LooResult:
    """Leave-one-out admissibility under the layered (per-position) cut."""
    admitted = 0
    for i in range(len(streams)):
        rest = [s for j, s in enumerate(streams) if j != i]
        if learn_layered_model(rest, width).admits(streams[i]):
            admitted += 1
    return LooResult(width=width, tested=len(streams), admitted=admitted)


def loo_margin_coverage(streams: Sequence[Sequence[int]], margin: int) -> LooResult:
    """Leave-one-out admissibility under the margin-widened width-1 cut."""
    admitted = 0
    for i in range(len(streams)):
        rest = [s for j, s in enumerate(streams) if j != i]
        if margin_alphabet_cut(rest, margin).admits(streams[i]):
            admitted += 1
    return LooResult(width=margin, tested=len(streams), admitted=admitted)


# ---------------------------------------------------------------------------
# Sample-size ceiling: when is an observed cut informative at all?
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SaturationCheck:
    """
    Separates "this cut is narrow" from "this corpus is small".

    A width-w cut over an alphabet of size ``a`` has capacity c = a^w windows and is fed
    ``samples`` = S observed windows. Under a uniform source the expected number of
    *distinct* windows is the coupon-collector value c·(1 − e^(−S/c)). Two regimes:

    * S ≫ c (``sampling_limited`` false) — uniformity predicts a nearly complete window
      set, so a full one is no evidence either way, while *missing* windows cannot be
      blamed on the corpus size and are genuine evidence of structure.
    * S ≲ c (``sampling_limited`` true) — uniformity predicts an incomplete window set on
      its own, so a narrow cut here proves nothing; ``structure_ratio`` must be compared
      against the uniform expectation rather than against the capacity.

    This is the diagnostic the key-bit result needed: every width ≤ 6 sits deep in the
    first regime with ratio 1.0, i.e. θ_w = 2 is a *confirmation of local uniformity*,
    not a failure to find structure that a bigger corpus might reveal.
    """

    width: int
    alphabet: int
    samples: int
    distinct: int
    capacity: int
    expected_distinct: float

    @property
    def sampling_limited(self) -> bool:
        """True when uniform sampling alone would leave >5% of the windows unseen."""
        return self.expected_distinct < 0.95 * self.capacity

    @property
    def structure_ratio(self) -> float:
        """observed / expected distinct windows; < 1 means windows are missing."""
        return self.distinct / self.expected_distinct if self.expected_distinct else 0.0

    @property
    def structure_evidence(self) -> bool:
        """Fewer windows than uniformity predicts, in the regime where that is meaningful."""
        return not self.sampling_limited and self.structure_ratio < 0.95

    def as_dict(self) -> dict[str, object]:
        return {
            "width": self.width,
            "alphabet": self.alphabet,
            "samples": self.samples,
            "distinct": self.distinct,
            "capacity": self.capacity,
            "expected_distinct": round(self.expected_distinct, 2),
            "structure_ratio": round(self.structure_ratio, 4),
            "sampling_limited": self.sampling_limited,
            "structure_evidence": self.structure_evidence,
        }


def saturation_check(streams: Sequence[Sequence[int]], width: int) -> SaturationCheck:
    """Coupon-collector diagnostic for the width-``width`` cut of ``streams``."""
    alphabet = len({v for s in streams for v in s})
    samples = sum(max(0, len(s) - width + 1) for s in streams)
    distinct = len(learn_window_model(streams, width).windows)
    capacity = alphabet**width
    expected = capacity * (1.0 - math.exp(-samples / capacity)) if capacity else 0.0
    return SaturationCheck(
        width=width,
        alphabet=alphabet,
        samples=samples,
        distinct=distinct,
        capacity=capacity,
        expected_distinct=expected,
    )


def sampling_limited_width(streams: Sequence[Sequence[int]], max_width: int = 24) -> int:
    """
    Smallest width at which the corpus can no longer saturate the window space.

    Below it a full window set means the source really is locally uniform; at or above it
    a narrow cut is explained by the corpus size alone.
    """
    for width in range(1, max_width + 1):
        if saturation_check(streams, width).sampling_limited:
            return width
    return max_width + 1


# ---------------------------------------------------------------------------
# Remainder streams: the coordinates a generator would actually constrain
# ---------------------------------------------------------------------------

#: (label, remainder key, anchor key) per cubic level; remainder ∈ [0, anchor²).
REMAINDER_LEVELS: tuple[tuple[str, str, str], ...] = (
    ("D1", "d1", "r1"),
    ("delta2", "delta2", "r2"),
    ("delta3", "delta3", "s3"),
    ("delta4", "delta4", "s4"),
    ("delta5", "delta5", "s5"),
)


def ratio_digits(value: int, modulus: int, base: int, length: int) -> tuple[int, ...]:
    """
    Base-``base`` digits of value/modulus ∈ [0,1), most significant first.

    Remainders live in intervals of wildly different sizes (R₁² for D1, S₅² for δ₅), so
    the digits of the *normalised* ratio are the only cross-key comparable symbols: they
    are uniform i.i.d. exactly when the remainder is uniform on its interval.
    """
    if base < 2:
        raise ValueError("base must be ≥ 2")
    if length < 1:
        raise ValueError("length must be ≥ 1")
    if modulus <= 0:
        raise ValueError("modulus must be positive")
    scaled = min((value * base**length) // modulus, base**length - 1)
    digits = []
    for _ in range(length):
        digits.append(scaled % base)
        scaled //= base
    return tuple(reversed(digits))


def remainder_digit_streams(
    *, level: str = "D1", base: int = 2, length: int = 32, min_n: int = 1
) -> list[tuple[int, ...]]:
    """
    Normalised-remainder digit stream per solved key, for one cubic level.

    Only keys whose modulus can actually *carry* ``length`` base-``base`` digits are kept
    (modulus ≥ base^length). Without that filter the low digits of a coarse ratio are an
    artefact of integer division — δ₃/S₃² has almost no resolution at these tiers — and the
    cut would report "structure" that is really quantisation.
    """
    try:
        _, rem_key, anchor_key = next(lv for lv in REMAINDER_LEVELS if lv[0] == level)
    except StopIteration:
        raise ValueError(f"unknown level {level!r}") from None
    needed = base**length
    streams = []
    for _, k in solved_keys(min_n):
        d = decompose_extended(k, max_level=5)
        modulus = int(d[anchor_key]) ** 2
        if modulus < needed:
            continue
        streams.append(ratio_digits(int(d[rem_key]), modulus, base, length))
    return streams


def usable_digit_length(*, level: str, base: int = 2, min_keys: int = 30, min_n: int = 1) -> int:
    """Longest digit stream for which at least ``min_keys`` keys have enough resolution."""
    _, _, anchor_key = next(lv for lv in REMAINDER_LEVELS if lv[0] == level)
    moduli = sorted(
        (int(decompose_extended(k, max_level=5)[anchor_key]) ** 2 for _, k in solved_keys(min_n)),
        reverse=True,
    )
    if len(moduli) < min_keys or moduli[min_keys - 1] < base:
        return 0
    return int(math.log(moduli[min_keys - 1], base))


def analyse_remainder_level(
    *, level: str, base: int, length: int, widths: Sequence[int], min_n: int = 1
) -> dict[str, object]:
    """Cut refinement + LOO + saturation diagnostics for one remainder level."""
    widths = [w for w in sorted(widths) if w <= length]
    streams = remainder_digit_streams(level=level, base=base, length=length, min_n=min_n)
    if len(streams) < 2 or not widths:
        return {
            "level": level,
            "base": base,
            "length": length,
            "keys": len(streams),
            "skipped": f"no width fits {length} base-{base} digits carried by ≥2 keys",
        }
    ref = refine_cuts(streams, widths)
    return {
        "level": level,
        "base": base,
        "length": length,
        "keys": len(streams),
        "refinement": ref.as_dict(),
        "loo": [loo_window_coverage(streams, w).as_dict() for w in sorted(widths)],
        "saturation": [saturation_check(streams, w).as_dict() for w in sorted(widths)],
        "sampling_limited_width": sampling_limited_width(streams),
    }


def run_remainder_backtest(
    *,
    min_n: int = 1,
    base: int = 2,
    length: int | None = None,
    min_keys: int = 40,
    widths: Sequence[int] = (1, 2, 3, 4, 5, 6, 8, 10, 12),
    levels: Sequence[str] = ("D1", "delta2", "delta3", "delta4", "delta5"),
) -> dict[str, object]:
    """
    Apply the cut refinement to the remainder coordinates instead of the raw key bits.

    Key bits are uniform by construction, so the earlier θ_w = 2 result was a property of
    the encoding, not of the corpus. The δ/D1 remainders are the coordinates a structured
    key generator would bias, and every level is reported with its resolution filter and
    its sample-size regime, so neither quantisation nor corpus size can masquerade as
    structure. ``length=None`` picks, per level, the longest stream that at least
    ``min_keys`` keys can support.
    """
    bit_streams = [bit_stream(k, n) for n, k in solved_keys(min_n)]
    levels_out: list[dict[str, object]] = []
    for level in levels:
        n_digits = (
            length
            if length is not None
            else usable_digit_length(level=level, base=base, min_keys=min_keys, min_n=min_n)
        )
        if n_digits < 1:
            levels_out.append(
                {
                    "level": level,
                    "base": base,
                    "length": 0,
                    "keys": 0,
                    "skipped": f"fewer than {min_keys} keys carry one base-{base} digit",
                }
            )
            continue
        levels_out.append(
            analyse_remainder_level(
                level=level, base=base, length=n_digits, widths=widths, min_n=min_n
            )
        )
    return {
        "paper": "Klarner & Rivest, STAN-CS-72-263 (1972)",
        "min_n": min_n,
        "base": base,
        "length": length,
        "min_keys": min_keys,
        "key_bits_ceiling": {
            "sampling_limited_width": sampling_limited_width(bit_streams),
            "saturation": [saturation_check(bit_streams, w).as_dict() for w in sorted(widths)],
        },
        "levels": levels_out,
    }


def fixed_polyomino_counts(max_n: int = 7) -> list[int]:
    """t(n) for n = 1…max_n by direct enumeration of translation classes (paper's t(n))."""
    frontier = [frozenset({(0, 0)})]
    counts = [1]
    for _ in range(2, max_n + 1):
        grown: set[frozenset[tuple[int, int]]] = set()
        for shape in frontier:
            for cx, cy in shape:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    cell = (cx + dx, cy + dy)
                    if cell in shape:
                        continue
                    cells = set(shape) | {cell}
                    ox = min(c[0] for c in cells)
                    oy = min(c[1] for c in cells)
                    grown.add(frozenset((c[0] - ox, c[1] - oy) for c in cells))
        frontier = sorted(grown, key=sorted)
        counts.append(len(frontier))
    return counts


def run_corpus_backtest(
    *,
    min_n: int = 1,
    tower_widths: Sequence[int] = (1, 2, 3),
    margins: Sequence[int] = (0, 1, 2, 3),
    bit_widths: Sequence[int] = (1, 2, 3, 4, 5, 6),
    targets: Sequence[int] = (135, 140),
) -> dict[str, object]:
    """
    Klarner–Rivest cut refinement on the solved-key corpus.

    Two stream families are bounded:

    * the C-Theory coefficient tower (C₁, C₂, γ₃…γ₈) — 8 heterogeneous symbols per key,
      bounded with the layered cut (exact admissible-tuple count), and
    * the raw key bits — n homogeneous symbols per key, bounded with the shift-invariant
      cut (per-bit growth rate θ_w).

    Each family reports the refinement chain together with leave-one-out coverage, so a
    keyspace reduction is only claimed at widths where every held-out solved key is
    still admitted.
    """
    keys = solved_keys(min_n)
    tower_streams = [digit_tower_stream(k) for _, k in keys]
    bit_streams = [bit_stream(k, n) for n, k in keys]

    tower_models = refine_layered_cuts(tower_streams, tower_widths)
    tower_loo = [loo_layered_coverage(tower_streams, w).as_dict() for w in sorted(tower_widths)]
    tower_sound: dict[str, object] = {"width": None, "count": None, "bits": None}
    for entry, model in zip(tower_loo, tower_models):
        if entry["admitted"] == entry["tested"]:
            count = model.admissible_count()
            tower_sound = {
                "width": model.width,
                "count": count,
                "bits": round(math.log2(count), 2) if count else None,
            }

    margin_cuts = []
    margin_sound: dict[str, object] = {"margin": None, "count": None, "bits": None}
    for margin in sorted(margins):
        model = margin_alphabet_cut(tower_streams, margin)
        loo = loo_margin_coverage(tower_streams, margin)
        count = model.admissible_count()
        row = {
            "margin": margin,
            "alphabet_sizes": [len(b) for b in model.blocks],
            "admissible_count": count,
            "bits": round(math.log2(count), 2) if count else None,
            "loo_coverage_pct": loo.coverage_pct,
        }
        margin_cuts.append(row)
        if margin_sound["margin"] is None and loo.admitted == loo.tested:
            margin_sound = {"margin": margin, "count": count, "bits": row["bits"]}

    bit_ref = refine_cuts(bit_streams, bit_widths)
    bit_loo = [loo_window_coverage(bit_streams, w).as_dict() for w in sorted(bit_widths)]
    bit_sound: dict[str, object] = {"width": None, "bound": None}
    for entry, bound in zip(bit_loo, bit_ref.bounds):
        if entry["admitted"] == entry["tested"]:
            bit_sound = {"width": entry["width"], "bound": bound}

    projections = []
    for n in targets:
        row: dict[str, object] = {"n": n, "baseline_bits": float(n - 1)}
        bound = bit_sound["bound"]
        if bound is not None:
            bits = keyspace_bits(n - 1, float(bound))
            row.update(
                bit_model_width=bit_sound["width"],
                bit_model_growth=float(bound),
                bit_model_bits=round(bits, 2),
                bits_saved=round((n - 1) - bits, 2),
                kangaroo_bits=round(kangaroo_bits(bits), 2),
            )
        if tower_sound["bits"] is not None:
            row.update(
                tower_model_width=tower_sound["width"],
                tower_slots=tower_sound["count"],
                tower_bits=tower_sound["bits"],
            )
        if margin_sound["bits"] is not None:
            row.update(
                tower_margin=margin_sound["margin"],
                tower_margin_slots=margin_sound["count"],
                tower_margin_bits=margin_sound["bits"],
            )
        projections.append(row)

    counts = fixed_polyomino_counts(7)
    twig_bound = blocks_diagonal_bound(TWIG_L_BLOCKS).bound
    return {
        "paper": "Klarner & Rivest, STAN-CS-72-263 (1972)",
        "min_n": min_n,
        "keys_tested": len(keys),
        "reference_bounds": polyomino_reference_bounds(),
        "reference_check": {
            "t_n": counts,
            "t_n_root": [round(c ** (1.0 / (i + 1)), 4) for i, c in enumerate(counts)],
            "twig_bound_dominates": all(
                c ** (1.0 / (i + 1)) <= twig_bound for i, c in enumerate(counts)
            ),
        },
        "coefficient_tower": {
            "symbols": list(DIGIT_KEYS),
            "cuts": [m.as_dict() for m in tower_models],
            "loo": tower_loo,
            "sound": tower_sound,
            "margin_cuts": margin_cuts,
            "margin_sound": margin_sound,
            "alphabets": digit_alphabet_stats(min_n),
        },
        "key_bits": {
            "refinement": bit_ref.as_dict(),
            "loo": bit_loo,
            "sound": bit_sound,
        },
        "projections": projections,
    }
