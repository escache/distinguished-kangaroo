"""Prior-weighted Phase-3 budget allocation across existing C-Theory slots.

PWSK does **not** alter the cubic identity or the HuntSlot geometry.  It only
reweights GPU hop budgets that are already scheduled on the same
Σ(N) + HuntSlot + BEC jobs.  The reweighting combines two independent priors:

* FUSED-distance ranking – slots whose R₂ lies closer to the theoretical
  FUSED(N) centre receive higher prior mass;
* optional empirical D₁-band histogram derived from previously solved
  high-N private keys.

When both priors are flat the allocation collapses to a uniform per-slot
budget (modulo the classical √width factor).
"""

from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any, Sequence

from .ctheory import decompose_level1, fused_r2
from .pwsk import Prior, histogram_prior, theoretical_speedup, uniform_prior
from .puzzle_db import load_puzzles

__all__ = [
    "fused_distance_prior",
    "d1_histogram_prior",
    "allocate_slot_budgets",
    "annotate_manifest_budgets",
    "write_budget_manifest",
]


# -----------------------------------------------------------------------------
# Prior construction
# -----------------------------------------------------------------------------

def fused_distance_prior(
    configs: Sequence[dict[str, Any]],
    n: int = 135,
) -> Prior:
    """Construct a soft prior over slots from absolute FUSED distance.

    Each slot receives a weight proportional to ``1 / (1 + |R₂ − FUSED(N)|)``.
    The additive floor guarantees that even distant slots retain a non-zero
    share of the total budget.
    """
    if not configs:
        return uniform_prior(1)

    centre = fused_r2(n)
    weights = [
        1.0 / (1.0 + abs(float(cfg.get("r2", 0)) - centre))
        for cfg in configs
    ]
    total = sum(weights) or 1.0
    return Prior(tuple(w / total for w in weights))


@lru_cache(maxsize=8)
def _cached_d1_histogram_prior(
    n_strata: int = 16,
    min_n: int = 105,
    max_n: int = 130,
) -> Prior:
    """Internal cached builder for :func:`d1_histogram_prior`."""
    positions: list[float] = []
    for puz in load_puzzles():
        if not puz.solved or not puz.private_key:
            continue
        if not (min_n <= puz.number <= max_n):
            continue

        k = int(puz.private_key, 16)
        r1, _, d1 = decompose_level1(k)
        r1_sq = r1 * r1
        if r1_sq <= 0:
            continue

        pos = min(0.999999, max(0.0, d1 / r1_sq))
        positions.append(pos)

    if not positions:
        return uniform_prior(n_strata)
    return histogram_prior(positions, n_strata)


def d1_histogram_prior(
    n_strata: int = 16,
    *,
    min_n: int = 105,
    max_n: int = 130,
) -> Prior:
    """Empirical prior on the normalised ratio D₁ / R₁².

    The histogram is built exclusively from solved puzzles whose numbers lie
    inside the closed interval ``[min_n, max_n]``.  Positions are clamped to
    the open unit interval before binning.
    """
    return _cached_d1_histogram_prior(n_strata, min_n, max_n)


def clear_d1_histogram_cache() -> None:
    """Drop cached D₁ histogram priors (tests / puzzle-db reloads)."""
    _cached_d1_histogram_prior.cache_clear()


# -----------------------------------------------------------------------------
# Budget allocation helpers
# -----------------------------------------------------------------------------

def _d1_band_mass(
    prior: Prior,
    d1_lo: int,
    d1_hi: int,
    r1: int,
) -> float:
    """Integrate a histogram prior over a slot's D₁ interval in ratio space.

    Sums the probability mass of every histogram bin that overlaps the
    normalised interval ``[d1_lo / R₁², (d1_hi + 1) / R₁²]``.
    """
    r1_sq = max(1, r1 * r1)
    lo_r = max(0.0, d1_lo / r1_sq)
    hi_r = min(1.0, (d1_hi + 1) / r1_sq)

    if hi_r <= lo_r:
        return 1.0 / prior.n_strata

    mass = 0.0
    s = prior.n_strata
    # Piecewise-constant density: density in bin i is pi / (1/s) = pi * s.
    density_factor = float(s)
    for i, pi in enumerate(prior.masses):
        bin_lo = i / s
        bin_hi = (i + 1) / s
        overlap = max(0.0, min(hi_r, bin_hi) - max(lo_r, bin_lo))
        if overlap > 0.0:
            mass += pi * density_factor * overlap

    return max(mass, 1e-12)


def _allocate_by_largest_remainder(
    weights: Sequence[float],
    total: int,
    min_per_slot: int = 1,
) -> list[int]:
    """Allocate an integer total with the largest-remainder (Hamilton) method.

    Each item receives at least ``min_per_slot``; leftover units are distributed
    proportional to ``weights``, with remainders assigned to the largest
    fractional parts so the sum is exact.
    """
    n = len(weights)
    if n == 0:
        return []
    if total < n * min_per_slot:
        raise ValueError("total budget too small for minimum per slot")

    allocation = [min_per_slot] * n
    remaining = total - n * min_per_slot
    if remaining == 0:
        return allocation

    total_weight = sum(weights)
    if total_weight <= 0:
        # Flat remainder when weights vanish.
        q, r = divmod(remaining, n)
        for i in range(n):
            allocation[i] += q + (1 if i < r else 0)
        return allocation

    extras = [(w / total_weight) * remaining for w in weights]
    floors = [int(math.floor(e)) for e in extras]
    fractions = [e - f for e, f in zip(extras, floors)]
    for i, f in enumerate(floors):
        allocation[i] += f

    leftover = remaining - sum(floors)
    if leftover > 0:
        order = sorted(range(n), key=lambda i: fractions[i], reverse=True)
        for idx in order[:leftover]:
            allocation[idx] += 1

    return allocation


# -----------------------------------------------------------------------------
# Main allocation
# -----------------------------------------------------------------------------

def allocate_slot_budgets(
    configs: Sequence[dict[str, Any]],
    *,
    total_budget: int,
    n: int = 135,
    use_d1_histogram: bool = True,
) -> list[dict[str, Any]]:
    """Allocate integer hop budgets across slots under a PWSK prior.

    Relative weight of slot *i*::

        wᵢ ∝ π_fused(i) · π_d1(i) · √widthᵢ

    Budgets are integers via largest-remainder allocation so
    ``sum(pwsk_budget) == total_budget`` and every slot gets ≥ 1.
    """
    if not configs:
        return []
    if total_budget < len(configs):
        raise ValueError("total_budget must be ≥ number of slots")

    for i, cfg in enumerate(configs):
        for key in ("r2", "r1", "d1_lo", "d1_hi"):
            if key not in cfg:
                raise KeyError(f"config[{i}] missing required field {key!r}")

    fused_prior = fused_distance_prior(configs, n=n)
    d1_prior = d1_histogram_prior() if use_d1_histogram else uniform_prior(16)

    raw_weights: list[float] = []
    for i, cfg in enumerate(configs):
        width = max(1, int(cfg["d1_hi"]) - int(cfg["d1_lo"]) + 1)
        pi_f = fused_prior.masses[i]
        pi_d = (
            _d1_band_mass(
                d1_prior,
                int(cfg["d1_lo"]),
                int(cfg["d1_hi"]),
                int(cfg["r1"]),
            )
            if use_d1_histogram
            else 1.0
        )
        raw_weights.append(pi_f * pi_d * math.sqrt(width))

    budgets = _allocate_by_largest_remainder(raw_weights, total_budget, min_per_slot=1)
    norm = sum(raw_weights) or 1.0

    out: list[dict[str, Any]] = []
    for i, cfg in enumerate(configs):
        out.append({
            **cfg,
            "pwsk_weight": round(raw_weights[i] / norm, 8),
            "pwsk_budget": budgets[i],
            "algorithm": cfg.get("algorithm") or "d1_kangaroo",
            "pwsk_note": "budget reweight only — same Hunt Slot geometry",
        })
    return out


# -----------------------------------------------------------------------------
# Manifest annotation and file I/O
# -----------------------------------------------------------------------------

def annotate_manifest_budgets(
    manifest: dict[str, Any],
    *,
    total_budget: int | None = None,
    use_d1_histogram: bool = True,
) -> dict[str, Any]:
    """Return a copy of a GPU manifest with PWSK budgets attached.

    When ``total_budget`` is omitted, sum any ``max_steps`` fields; otherwise
    fall back to a classical √width proxy per slot.
    """
    configs = list(manifest.get("configs") or [])
    if not configs:
        return {**manifest, "pwsk": {"enabled": False, "reason": "no configs"}}

    if total_budget is None:
        steps = [int(c["max_steps"]) for c in configs if c.get("max_steps")]
        if steps:
            total_budget = sum(steps)
        else:
            total_budget = sum(
                max(
                    1,
                    int(math.sqrt(max(1, int(c["d1_hi"]) - int(c["d1_lo"]) + 1))),
                )
                for c in configs
            )

    n = int(manifest.get("puzzle") or 135)
    allocated = allocate_slot_budgets(
        configs,
        total_budget=total_budget,
        n=n,
        use_d1_histogram=use_d1_histogram,
    )
    fused_p = fused_distance_prior(configs, n=n)

    return {
        **manifest,
        "configs": allocated,
        "pwsk": {
            "enabled": True,
            "total_budget": total_budget,
            "use_d1_histogram": use_d1_histogram,
            "fused_prior_entropy_bits": round(fused_p.entropy_bits(), 4),
            "theoretical_speedup_vs_flat_fused": round(
                theoretical_speedup(fused_p), 4,
            ),
            "note": "Same slots; prior-weighted Phase-3 budget only",
        },
    }


def write_budget_manifest(
    src: Path | str,
    dst: Path | str | None = None,
    *,
    total_budget: int | None = None,
    use_d1_histogram: bool = True,
) -> dict[str, Any]:
    """Load a manifest, annotate PWSK budgets, and write ``*_pwsk.json``."""
    path = Path(src)
    manifest = json.loads(path.read_text())
    annotated = annotate_manifest_budgets(
        manifest,
        total_budget=total_budget,
        use_d1_histogram=use_d1_histogram,
    )
    out = Path(dst) if dst else path.with_name(path.stem + "_pwsk.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(annotated, indent=2) + "\n")
    return annotated
