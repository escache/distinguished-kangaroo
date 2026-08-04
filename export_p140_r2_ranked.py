#!/usr/bin/env python3
"""
Export all feasible #140 R2 values ranked by FUSED distance (Tier I).

Mirrors export_p135_r2_ranked.py for puzzle #140.

  .venv/bin/python export_p140_r2_ranked.py
  .venv/bin/python export_p140_r2_ranked.py -o output/p140_r2_fused_ranked.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kangaroo_solver.ctheory import DEFAULT_FUSED_WEIGHTS, fused_r2, s3_deterministic
from kangaroo_solver.research import enumerate_feasible_r2_lattice, rank_feasible_r2_by_fused


def parse_fused_weights(spec: str) -> dict[str, float]:
    weights: dict[str, float] = {}
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        k, _, v = part.partition("=")
        k, v = k.strip(), v.strip()
        if k not in ("linreg", "gap5", "gap15"):
            raise SystemExit(f"unknown fused weight key: {k}")
        weights[k] = float(v)
    return weights or DEFAULT_FUSED_WEIGHTS


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "-o",
        type=Path,
        default=Path("papers/snapshots/p140_r2_fused_ranked.json"),
    )
    ap.add_argument("--fused-weights", default="linreg=8,gap15=1", help="e.g. linreg=8,gap15=1")
    args = ap.parse_args()

    n = 140
    fused_weights = parse_fused_weights(args.fused_weights)
    fused_val = fused_r2(n, weights=fused_weights)
    lattice = enumerate_feasible_r2_lattice(n)
    ranked = rank_feasible_r2_by_fused(n, fused_weights=fused_weights)

    payload = {
        "puzzle": n,
        "tier": "I",
        "fused_r2": round(fused_val, 4),
        "s3_anchor": s3_deterministic(n),
        "feasible_r2_count": len(lattice),
        "r2_range": [min(lattice), max(lattice)] if lattice else [],
        "ordering": "ascending |R2 - FUSED| (TRAILING not prioritized)",
        "level9_note": "S9 = floor(2^((N-1)/19683)); 3^9=19683 — untested until new puzzle solves",
        "ranked": ranked,
        "top12": ranked[:12],
    }

    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(json.dumps(payload, indent=2))
    print(f"Wrote {args.o} ({len(ranked)} R2 values)")
    top = ranked[0]
    print(f"  #1: R2={top['r2']} (Δ={top['fused_distance']:.0f}, {top['fused_distance_pct']:.4f}%)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
