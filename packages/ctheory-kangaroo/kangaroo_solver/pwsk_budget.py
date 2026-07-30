"""Prior-weighted Phase-3 budget allocation across existing C-Theory slots.

PWSK does **not** change the cubic identity or slot geometry. It only reweights
GPU hop budgets on the same Σ(N)+HuntSlot+BEC jobs using:

* FUSED-distance ranking (closer R₂ → higher prior mass)
* optional D₁-band histogram prior from solved high-N keys

Against a flat prior this collapses to uniform per-slot budgets.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from .ctheory import decompose_level1, fused_r2
from .pwsk import Prior, histogram_prior, theoretical_speedup, uniform_prior
from .puzzle_db import load_puzzles


def fused_distance_prior(configs: list[dict[str, Any]], n: int = 135) -> Prior:
    """Softmax-like prior over slots from |R₂ − FUSED(N)| (nearest wins)."""
    if not configs:
        return uniform_prior(1)
    center = fused_r2(n)
    # Inverse-distance weights with a floor so far slots still get budget.
    weights: list[float] = []
    for cfg in configs:
        dist = abs(int(cfg["r2"]) - center)
        weights.append(1.0 / (1.0 + dist))
    z = sum(weights) or 1.0
    return Prior(tuple(w / z for w in weights))


def d1_histogram_prior(n_strata: int = 16, *, min_n: int = 105, max_n: int = 130) -> Prior:
    """Empirical prior on normalized D₁/R₁² from solved high-N keys."""
    positions: list[float] = []
    for puz in load_puzzles():
        if not puz.solved or not puz.private_key:
            continue
        if puz.number < min_n or puz.number > max_n:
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


def _d1_band_mass(prior: Prior, d1_lo: int, d1_hi: int, r1: int) -> float:
    """Integrate histogram prior over the slot's D1 interval in ratio space."""
    r1_sq = max(1, r1 * r1)
    lo_r = max(0.0, d1_lo / r1_sq)
    hi_r = min(1.0, (d1_hi + 1) / r1_sq)
    if hi_r <= lo_r:
        return 1.0 / prior.n_strata
    s = prior.n_strata
    mass = 0.0
    for i, pi in enumerate(prior.masses):
        bin_lo = i / s
        bin_hi = (i + 1) / s
        overlap = max(0.0, min(hi_r, bin_hi) - max(lo_r, bin_lo))
        if overlap > 0:
            mass += pi * (overlap / max(1e-12, bin_hi - bin_lo)) * (bin_hi - bin_lo)
    # mass above is already π·overlap_width; renormalize softly
    return max(mass, 1e-12)


def allocate_slot_budgets(
    configs: list[dict[str, Any]],
    *,
    total_budget: int,
    n: int = 135,
    use_d1_histogram: bool = True,
) -> list[dict[str, Any]]:
    """
    Return configs with ``pwsk_budget`` and ``pwsk_weight`` fields.

    Weighting: w_i ∝ π_fused(i) · π_d1(i) · √width_i  (classical PWSK form).
    """
    if not configs:
        return []
    if total_budget < len(configs):
        raise ValueError("total_budget must be ≥ number of slots")

    fused_prior = fused_distance_prior(configs, n=n)
    d1_prior = d1_histogram_prior() if use_d1_histogram else uniform_prior(16)

    raw: list[float] = []
    for i, cfg in enumerate(configs):
        width = max(1, int(cfg["d1_hi"]) - int(cfg["d1_lo"]) + 1)
        pi_f = fused_prior.masses[i]
        pi_d = _d1_band_mass(d1_prior, int(cfg["d1_lo"]), int(cfg["d1_hi"]), int(cfg["r1"]))
        if not use_d1_histogram:
            pi_d = 1.0
        raw.append(pi_f * pi_d * math.sqrt(width))

    z = sum(raw) or 1.0
    out: list[dict[str, Any]] = []
    spent = 0
    for i, cfg in enumerate(configs):
        if i < len(configs) - 1:
            b = max(1, int(total_budget * (raw[i] / z)))
            spent += b
        else:
            b = max(1, total_budget - spent)
        enriched = {
            **cfg,
            "pwsk_weight": round(raw[i] / z, 8),
            "pwsk_budget": b,
            "algorithm": cfg.get("algorithm") or "d1_kangaroo",
            "pwsk_note": "budget reweight only — same Hunt Slot geometry",
        }
        out.append(enriched)
    return out


def annotate_manifest_budgets(
    manifest: dict[str, Any],
    *,
    total_budget: int | None = None,
    use_d1_histogram: bool = True,
) -> dict[str, Any]:
    """Mutate-copy a GPU manifest with PWSK budgets on each config."""
    configs = list(manifest.get("configs") or [])
    if not configs:
        return {**manifest, "pwsk": {"enabled": False, "reason": "no configs"}}

    # Default total budget: sum of classical max_steps when present, else √W proxy.
    if total_budget is None:
        steps = [int(c["max_steps"]) for c in configs if c.get("max_steps")]
        if steps:
            total_budget = sum(steps)
        else:
            total_budget = sum(
                max(1, int(math.sqrt(max(1, int(c["d1_hi"]) - int(c["d1_lo"]) + 1))))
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
            "theoretical_speedup_vs_flat_fused": round(theoretical_speedup(fused_p), 4),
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
    path = Path(src)
    manifest = json.loads(path.read_text())
    annotated = annotate_manifest_budgets(
        manifest,
        total_budget=total_budget,
        use_d1_histogram=use_d1_histogram,
    )
    out = Path(dst) if dst else path.with_name(path.stem + "_pwsk.json")
    out.write_text(json.dumps(annotated, indent=2))
    return annotated
