"""Hunt planning helpers: tier windows, anchor R2 targets, calibration summaries."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from .ctheory import (
    fused_r2,
    kangaroo_ops,
    r2_gap15,
    r2_gap5,
    r2_linreg,
    r2_pn_weighted,
    s3_deterministic,
    s4_deterministic,
)
from .puzzle_db import get_puzzle
from .research import enumerate_feasible_r2_lattice, sequence_r2_gap5_predict
from .wrapped_export import ExportTier


def default_r2_pct(n: int, tier: ExportTier) -> float:
    """R₂ window width; N≥140 uses ±5% minimum per manuscript §4.17."""
    base = {
        "minimal": 0.0,
        "anchor": 0.0,
        "narrow": 0.0,
        "focus": 0.03,
        "lattice": 0.0,
        "quick": 0.01,
        "normal": 0.03,
        "wide": 0.05,
    }[tier]
    if n >= 140 and tier in ("focus", "normal", "quick"):
        return max(base, 0.05)
    return base


@dataclass(frozen=True)
class R2Anchor:
    r2: int
    label: str
    source: str


def anchor_r2_targets(n: int) -> list[R2Anchor]:
    """
  Priority-ordered R₂ anchors for post-#135 hunts (e.g. #140).

  gap5 requires puzzle #135 private key in the database.
  """
    out: list[R2Anchor] = []
    seen: set[int] = set()

    def add(r2: int, label: str, source: str) -> None:
        if r2 > 0 and r2 not in seen:
            seen.add(r2)
            out.append(R2Anchor(r2=r2, label=label, source=source))

    gap5 = sequence_r2_gap5_predict(n)
    if gap5 is not None:
        add(gap5, "gap5_predict", f"R2({n-5})^2 / R2({n-10}) from solved keys")
    add(int(round(fused_r2(n))), "fused", "mean(gap5, gap15, linreg, pn_weighted)")
    g15 = r2_gap15(n)
    if g15 is not None:
        add(int(round(g15)), "gap15", f"R2({n-15})^2 / R2({n-30})")
    add(int(round(r2_linreg(n))), "linreg", "log₂ R₂ ≈ 0.1115·N − 0.0871")
    return out


def calibration_summary(n: int) -> dict[str, Any]:
    """Live numbers for playbook / diagram generation."""
    target = get_puzzle(n)
    if not target:
        raise ValueError(f"puzzle #{n} not in database")

    fused = fused_r2(n)
    lattice = enumerate_feasible_r2_lattice(n)
    anchors = anchor_r2_targets(n)
    p135 = get_puzzle(135)
    classical_ops = kangaroo_ops(n - 1)

    return {
        "puzzle": n,
        "address": target.address,
        "pubkey": target.public_key,
        "range_min_hex": f"{target.range_min:#x}",
        "range_max_hex": f"{target.range_max:#x}",
        "s3": s3_deterministic(n),
        "s4": s4_deterministic(n),
        "fused_r2": round(fused, 1),
        "linreg_r2": round(r2_linreg(n), 1),
        "pn_weighted_r2": round(r2_pn_weighted(n), 1),
        "gap5_r2": r2_gap5(n),
        "gap15_r2": r2_gap15(n),
        "gap5_seq": sequence_r2_gap5_predict(n),
        "lattice_count": len(lattice),
        "lattice_min": min(lattice) if lattice else 0,
        "lattice_max": max(lattice) if lattice else 0,
        "anchors": [
            {"r2": a.r2, "label": a.label, "source": a.source} for a in anchors[:5]
        ],
        "puzzle135_key_loaded": bool(p135 and p135.private_key),
        "classical_ops_bits": round(math.log2(classical_ops), 2),
        "default_r2_pct_focus": default_r2_pct(n, "focus"),
        "default_r2_pct_normal": default_r2_pct(n, "normal"),
    }
