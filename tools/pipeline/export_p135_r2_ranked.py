#!/usr/bin/env python3
"""
Export all feasible #135 R2 values ranked by FUSED distance (Tier I).

Writes papers/snapshots/p135_r2_fused_ranked.json for audit and GPU ordering.

  python3 export_p135_r2_ranked.py
  python3 export_p135_r2_ranked.py -o output/p135_r2_fused_ranked.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kangaroo_solver.ctheory import fused_r2, s3_deterministic
from kangaroo_solver.research import enumerate_feasible_r2_lattice, rank_feasible_r2_by_fused


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "-o",
        type=Path,
        default=Path("papers/snapshots/p135_r2_fused_ranked.json"),
    )
    args = ap.parse_args()

    n = 135
    fused = fused_r2(n)
    lattice = enumerate_feasible_r2_lattice(n)
    ranked = rank_feasible_r2_by_fused(n)

    payload = {
        "puzzle": n,
        "tier": "I",
        "fused_r2": round(fused, 4),
        "s3_anchor": s3_deterministic(n),
        "feasible_r2_count": len(lattice),
        "r2_range": [min(lattice), max(lattice)] if lattice else [],
        "ordering": "ascending |R2 - FUSED| (TRAILING not prioritized)",
        "level9_note": "S9 = floor(2^((N-1)/19683)); 3^9=19683 — untested until new puzzle solves",
        "ranked": ranked,
        "top12": ranked[:12],
        "trailing_r2_rank": next(
            (r for r in ranked if r["r2"] == 32_003),
            None,
        ),
    }

    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(json.dumps(payload, indent=2))
    print(f"Wrote {args.o} ({len(ranked)} R2 values)")
    top = ranked[0]
    print(f"  #1: R2={top['r2']} (Δ={top['fused_distance']:.0f}, {top['fused_distance_pct']:.4f}%)")
    if payload["trailing_r2_rank"]:
        tr = payload["trailing_r2_rank"]
        print(f"  TRAILING R2=32003 at rank {tr['rank']} ({tr['fused_distance_pct']:+.2f}%)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
