"""Prior-Weighted Stratified Kangaroo (PWSK) — novel bounded ECDLP search.

Novelty
-------
Classical Pollard's kangaroo treats the unknown scalar as uniform on ``[L, U]``
and therefore spends equal search effort everywhere.  When a *prior* over the
normalized position

    pos = (k - L) / (U - L + 1) ∈ [0, 1)

is available (empirical histogram from solved Bitcoin-puzzle tiers, a C-Theory
band, TRAILING-centered bump, …), the asymptotically optimal policy is to
**stratify** the interval and allocate group-operation budget in proportion to

    b_s  ∝  π_s · √w_s

where ``π_s`` is prior mass on stratum ``s`` and ``w_s`` its width.  A single
*shared wild herd* starting at the target public key ``P`` walks once; each
stratum runs its own tame herd into a shared distinguished-point table tagged
by stratum id.  The first wild/tame collision that verifies recovers ``k``.

This is *not* a sub-√W break of secp256k1.  Against keys drawn from the same
prior it yields a constant-factor reduction in expected hops versus uniform
kangaroo; against a flat prior it collapses to ordinary kangaroo (sanity
check).  Address-only puzzles (#71 class) still cannot run it — a public key
is required for the wild herd.

Algorithm sketch
----------------
1. Build discrete prior ``π`` on ``S`` equal-width strata of ``[L, U]``.
2. Allocate hop budgets ``b_s = B · π_s · √w_s / Z``.
3. Tame phase: for each stratum, launch ``tame_per_stratum`` walks from random
   starts inside the stratum, store DPs as ``(x_key → (stratum, distance))``.
4. Wild phase: one herd from ``P + offset·G``, collide against the shared table.
5. On collision: ``k = L_s + tame_dist - wild_dist``; verify against ``P``.

References in this repo: ``kangaroo_solver/kangaroo.py`` (classical baseline),
``kangaroo_solver/ctheory.py`` (structural priors), ``analyze_creator_generator.py``
(empirical uniformity of solved keys — use as the null prior).
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .fast_ec import decompress_pubkey, point_add, scalar_mul, verify_private_key
from .kangaroo import _is_dp, _precompute_jumps, _step, _x_key
from .reduction import optimal_dp_bits
from .secp256k1 import N, P, compress_pubkey


@dataclass(frozen=True)
class Stratum:
    index: int
    lo: int
    hi: int
    prior: float
    budget: int

    @property
    def width(self) -> int:
        return max(1, self.hi - self.lo + 1)


@dataclass
class PWSKResult:
    private_key: int
    range_min: int
    range_max: int
    stratum_index: int
    tame_hits: int
    wild_hops: int
    dp_bits: int
    strata_used: int
    prior_entropy_bits: float
    algorithm: str = "pwsk"


@dataclass
class Prior:
    """Histogram prior over normalized position in [0, 1)."""

    masses: tuple[float, ...]  # length S, sums to 1

    @property
    def n_strata(self) -> int:
        return len(self.masses)

    def entropy_bits(self) -> float:
        h = 0.0
        for p in self.masses:
            if p > 0:
                h -= p * math.log2(p)
        return h


def uniform_prior(n_strata: int) -> Prior:
    if n_strata < 1:
        raise ValueError("n_strata must be >= 1")
    mass = 1.0 / n_strata
    return Prior(tuple(mass for _ in range(n_strata)))


def histogram_prior(positions: list[float], n_strata: int, *, pseudocount: float = 0.5) -> Prior:
    """Build a prior from normalized positions in [0, 1).

    Laplace / Dirichlet(pseudocount) smoothing keeps empty bins searchable.
    """
    if n_strata < 1:
        raise ValueError("n_strata must be >= 1")
    counts = [pseudocount] * n_strata
    for pos in positions:
        if pos < 0 or pos >= 1:
            # Allow pos==1 by folding into last bin.
            if pos == 1.0:
                counts[-1] += 1.0
                continue
            raise ValueError(f"position {pos} outside [0, 1]")
        idx = min(n_strata - 1, int(pos * n_strata))
        counts[idx] += 1.0
    total = sum(counts)
    return Prior(tuple(c / total for c in counts))


def prior_from_solved_puzzles(n_strata: int = 16, *, max_bits: int | None = 70) -> Prior:
    """Empirical prior from known private keys in ``data/puzzle_targets.csv``."""
    from .puzzle_db import load_puzzles

    positions: list[float] = []
    for puz in load_puzzles():
        if not puz.solved:
            continue
        if max_bits is not None and puz.number > max_bits:
            continue
        width = puz.range_max - puz.range_min + 1
        if width <= 0 or puz.private_key is None:
            continue
        # private_key field is hex string on PuzzleTarget
        k = int(puz.private_key, 16)
        positions.append((k - puz.range_min) / width)
    if not positions:
        return uniform_prior(n_strata)
    return histogram_prior(positions, n_strata)


def _allocate_budgets(
    range_min: int,
    range_max: int,
    prior: Prior,
    total_budget: int,
) -> list[Stratum]:
    width = range_max - range_min + 1
    s = prior.n_strata
    raw: list[tuple[int, int, float, float]] = []
    # (lo, hi, prior, pi * sqrt(w))
    for i, pi in enumerate(prior.masses):
        lo = range_min + (width * i) // s
        hi = range_min + (width * (i + 1)) // s - 1
        if i == s - 1:
            hi = range_max
        w = max(1, hi - lo + 1)
        weight = pi * math.sqrt(w)
        raw.append((lo, hi, pi, weight))
    z = sum(t[3] for t in raw) or 1.0
    strata: list[Stratum] = []
    spent = 0
    for i, (lo, hi, pi, weight) in enumerate(raw):
        if i < s - 1:
            b = int(total_budget * (weight / z))
            spent += b
        else:
            b = max(0, total_budget - spent)
        # Always give empty-prior strata a tiny floor so the null model still works.
        b = max(b, 64 if pi > 0 else 0)
        strata.append(Stratum(index=i, lo=lo, hi=hi, prior=pi, budget=b))
    return strata


def recommended_pwsk_budget(range_min: int, range_max: int) -> int:
    width = max(1, range_max - range_min + 1)
    # Match the classical solver's rough envelope: O(√W) with a safety factor.
    return int(max(200_000, min(4.0 * 2.08 * math.sqrt(width), 80_000_000)))


def _herd_count(width: int, n_strata: int) -> int:
    """Scale herds similar to classical kangaroo, split across strata."""
    root = max(1, int(math.isqrt(width)))
    total = min(128, max(16, root // 4096 or 16))
    return max(2, total // max(1, n_strata))


def pwsk_solve(
    pubkey_hex: str,
    range_min: int,
    range_max: int,
    *,
    prior: Prior | None = None,
    n_strata: int = 16,
    total_budget: int | None = None,
    tame_per_stratum: int | None = None,
    dp_bits: int | None = None,
    seed: int = 0,
    use_negation: bool = True,
) -> PWSKResult | None:
    """Run Prior-Weighted Stratified Kangaroo on a pubkey-known bounded ECDLP."""
    if range_min > range_max:
        return None
    if range_min == range_max:
        if verify_private_key(range_min, pubkey_hex):
            return PWSKResult(
                private_key=range_min,
                range_min=range_min,
                range_max=range_max,
                stratum_index=0,
                tame_hits=1,
                wild_hops=0,
                dp_bits=0,
                strata_used=1,
                prior_entropy_bits=0.0,
            )
        return None

    width = range_max - range_min + 1
    prior = prior or uniform_prior(n_strata)
    if prior.n_strata != n_strata:
        n_strata = prior.n_strata
    total_budget = total_budget or recommended_pwsk_budget(range_min, range_max)
    dp_bits = dp_bits if dp_bits is not None else optimal_dp_bits(width)
    if tame_per_stratum is None:
        tame_per_stratum = _herd_count(width, n_strata)
    strata = _allocate_budgets(range_min, range_max, prior, total_budget)

    q = decompress_pubkey(pubkey_hex)
    jumps, jump_pts = _precompute_jumps()
    rng = random.Random(seed)

    # Shared DP table: x_key -> (stratum_lo, absolute_distance_from_stratum_lo)
    tame: dict[int, tuple[int, int]] = {}
    for st in strata:
        if st.budget <= 0:
            continue
        steps_each = max(1, st.budget // max(1, tame_per_stratum))
        # Give high-prior strata more herds (re-allocate herd count).
        herds = tame_per_stratum
        if st.prior > 0:
            herds = max(tame_per_stratum, int(tame_per_stratum * (1.0 + 3.0 * st.prior * n_strata)))
        for _ in range(herds):
            offset = rng.randrange(0, st.width)
            dist = offset
            pos = scalar_mul(st.lo + offset)
            if pos is None:
                continue
            for _ in range(steps_each):
                x = pos[0]
                if _is_dp(x, dp_bits):
                    tame.setdefault(_x_key(x, use_negation), (st.lo, dist))
                pos, dist = _step(pos, dist, jumps, jump_pts)
                if pos is None:
                    break

    tame_hits = len(tame)
    if not tame:
        return None

    # Shared wild herds — same hop budget as classical max_wild_steps scale.
    wild_budget = max(total_budget, sum(st.budget for st in strata))
    n_wild = max(4, tame_per_stratum * 2)
    for _ in range(n_wild):
        dist_w = rng.randrange(0, width)
        pos_w = point_add(q, scalar_mul(dist_w))
        if pos_w is None:
            continue
        for hop in range(1, wild_budget + 1):
            x = pos_w[0]
            if _is_dp(x, dp_bits):
                hit = tame.get(_x_key(x, use_negation))
                if hit is not None:
                    stratum_lo, tame_dist = hit
                    k = (stratum_lo + tame_dist - dist_w) % N
                    if range_min <= k <= range_max and verify_private_key(k, pubkey_hex):
                        sidx = 0
                        for st in strata:
                            if st.lo <= k <= st.hi:
                                sidx = st.index
                                break
                        return PWSKResult(
                            private_key=k,
                            range_min=range_min,
                            range_max=range_max,
                            stratum_index=sidx,
                            tame_hits=tame_hits,
                            wild_hops=hop,
                            dp_bits=dp_bits,
                            strata_used=sum(1 for st in strata if st.budget > 0),
                            prior_entropy_bits=prior.entropy_bits(),
                        )
            pos_w, dist_w = _step(pos_w, dist_w, jumps, jump_pts)
            if pos_w is None:
                break
    return None


def theoretical_speedup(prior: Prior) -> float:
    """Expected hop-ratio of uniform kangaroo vs optimally weighted strata.

    For equal-width strata, uniform cost ∝ S · √(W/S) = √(S·W).
    Weighted cost ∝ (Σ √π_s) · √(W/S) * S^0 … under the allocation b_s ∝ π_s √w
    the leading constant relative to uniform is

        speedup ≈ 1 / Σ_s π_s   (trivial) — more carefully, the Cauchy bound:

        E_uniform / E_weighted  ≳  (1/S) / (Σ π_s²)     for equal widths

    We report the simple effective-sample ratio:

        S_eff = 1 / Σ π_s²
        speedup ≈ S / S_eff     (≥ 1, = 1 iff uniform)

    which is 1 for a flat prior and grows as the prior concentrates.
    """
    s = prior.n_strata
    sum_sq = sum(p * p for p in prior.masses)
    if sum_sq <= 0:
        return 1.0
    s_eff = 1.0 / sum_sq
    return max(1.0, s / s_eff)


def benchmark_against_uniform(
    *,
    bits: int = 20,
    trials: int = 8,
    n_strata: int = 8,
    seed: int = 0,
    concentrated: bool = True,
) -> dict:
    """Compare PWSK vs classical kangaroo hop counts on synthetic keys.

    If ``concentrated``, keys are drawn from a peaked prior (first quarter of
    the range gets most mass) and PWSK is given that prior — expected win.
    If not, keys are uniform and PWSK uses a flat prior — expected tie.
    """
    from .kangaroo import pollard_kangaroo_fast

    rng = random.Random(seed)
    lo = 1 << (bits - 1)
    hi = (1 << bits) - 1
    width = hi - lo + 1

    if concentrated:
        masses = []
        for i in range(n_strata):
            # Exponentially decaying prior toward low end.
            masses.append(2.0 ** (-i))
        z = sum(masses)
        prior = Prior(tuple(m / z for m in masses))

        def draw_key() -> int:
            # Sample stratum by prior, then uniform inside.
            u = rng.random()
            acc = 0.0
            for i, p in enumerate(prior.masses):
                acc += p
                if u <= acc:
                    s_lo = lo + (width * i) // n_strata
                    s_hi = lo + (width * (i + 1)) // n_strata - 1
                    if i == n_strata - 1:
                        s_hi = hi
                    return rng.randrange(s_lo, s_hi + 1)
            return rng.randrange(lo, hi + 1)
    else:
        prior = uniform_prior(n_strata)

        def draw_key() -> int:
            return rng.randrange(lo, hi + 1)

    budget = min(recommended_pwsk_budget(lo, hi), int(8 * 2.08 * math.sqrt(width)))
    # Cap for interactive demos / CI — still O(√W).
    budget = max(20_000, min(budget, 150_000))
    pwsk_hops: list[int] = []
    classic_hops: list[int] = []
    pwsk_hits = 0
    classic_hits = 0

    for t in range(trials):
        k = draw_key()
        pt = scalar_mul(k)
        if pt is None:
            continue
        pub = compress_pubkey(pt)

        r1 = pwsk_solve(
            pub, lo, hi, prior=prior, n_strata=n_strata,
            total_budget=budget, tame_per_stratum=4, seed=seed + 17 * t,
        )
        if r1 is not None:
            pwsk_hits += 1
            pwsk_hops.append(r1.wild_hops)

        r2 = pollard_kangaroo_fast(
            pub, lo, hi, max_wild_steps=budget, tame_kangaroos=8, seed=seed + 17 * t + 1,
        )
        if r2 is not None:
            classic_hits += 1
            classic_hops.append(r2.wild_hops)

    def mean(xs: list[int]) -> float:
        return sum(xs) / len(xs) if xs else float("nan")

    return {
        "bits": bits,
        "trials": trials,
        "concentrated": concentrated,
        "n_strata": n_strata,
        "prior_entropy_bits": prior.entropy_bits(),
        "theoretical_speedup": round(theoretical_speedup(prior), 3),
        "pwsk_hit_rate": pwsk_hits / trials,
        "classic_hit_rate": classic_hits / trials,
        "pwsk_mean_hops": round(mean(pwsk_hops), 1),
        "classic_mean_hops": round(mean(classic_hops), 1),
        "empirical_speedup": round(mean(classic_hops) / mean(pwsk_hops), 3)
        if pwsk_hops and classic_hops and mean(pwsk_hops) > 0
        else None,
    }
