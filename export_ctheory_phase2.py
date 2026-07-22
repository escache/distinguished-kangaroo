#!/usr/bin/env python3
"""
Export Phase 2 Δ2 resolution manifest for puzzle #135.

Phase 2 ranks strategic Δ2 hints per (R2,C2) and builds Phase-3-ready
candidates (R1, C1, Q, D1 bounds) using the known pubkey.

  python3 export_ctheory_phase2.py --tier focus --no-trailing
  python3 export_ctheory_phase2.py --r2 31704 --c2 0
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kangaroo_solver.phase2 import feasible_delta2_interval
from kangaroo_solver.phase2_search import build_phase2_candidates, iter_phase2_jobs
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.research import DEFAULT_DELTA2_HINTS_MAX, sequence_delta2_gap5_predict
from kangaroo_solver.wrapped_export import tier_r2_pct


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--puzzle", type=int, default=135)
    ap.add_argument("--tier", default="focus", choices=("minimal", "focus", "quick", "normal", "wide"))
    ap.add_argument("--r2", type=int, default=None, help="Single (R2,C2) job instead of tier sweep")
    ap.add_argument("--c2", type=int, default=0)
    ap.add_argument("--max-hints", type=int, default=DEFAULT_DELTA2_HINTS_MAX)
    ap.add_argument("--max-jobs", type=int, default=32, help="Cap (R2,C2) jobs when using --tier")
    ap.add_argument("--no-trailing", action="store_true")
    ap.add_argument("-o", type=Path, default=Path("output/ctheory_phase2"))
    args = ap.parse_args()

    target = get_puzzle(args.puzzle)
    if not target or not target.public_key:
        raise SystemExit(f"puzzle #{args.puzzle} missing pubkey")
    lo, hi = target.range_min, target.range_max
    pub = target.public_key

    args.o.mkdir(parents=True, exist_ok=True)
    jobs_out: list[dict] = []

    if args.r2 is not None:
        job_list = [(0, args.r2, args.c2, "manual")]
    else:
        pct = tier_r2_pct(args.tier)  # type: ignore[arg-type]
        job_list = list(
            iter_phase2_jobs(args.puzzle, pct, include_trailing=not args.no_trailing),
        )[: args.max_jobs]

    total_candidates = 0
    for prio, r2, c2, label in job_list:
        bounds = feasible_delta2_interval(r2, c2, lo, hi)
        if bounds is None:
            continue
        pred = sequence_delta2_gap5_predict(args.puzzle, r2, c2)
        cands = build_phase2_candidates(
            args.puzzle, r2, c2,
            pubkey=pub,
            k_lo=lo,
            k_hi=hi,
            max_hints=args.max_hints,
            r2_label=label,
        )
        total_candidates += len(cands)
        jobs_out.append({
            "priority": prio,
            "r2": r2,
            "c2": c2,
            "label": label,
            "delta2_interval": {"lo": bounds[0], "hi": bounds[1]},
            "gap5_delta2_predict": pred,
            "candidate_count": len(cands),
            "candidates": [c.as_dict() for c in cands],
        })

    manifest = {
        "puzzle": args.puzzle,
        "pubkey": pub,
        "tier": args.tier if args.r2 is None else "manual",
        "include_trailing": not args.no_trailing,
        "max_hints": args.max_hints,
        "job_count": len(jobs_out),
        "total_candidates": total_candidates,
        "note": (
            "Phase 2 resolves Δ2 hints → Phase-3 candidates (Q = P−base·G). "
            "Run export_ctheory_gpu_d1.py for full D1 kangaroo configs."
        ),
        "jobs": jobs_out,
    }
    out_path = args.o / "manifest.json"
    out_path.write_text(json.dumps(manifest, indent=2))

    print(f"Phase 2 manifest → {out_path}")
    print(f"  jobs={len(jobs_out)}  candidates={total_candidates}  pubkey={pub[:20]}…")
    for job in jobs_out[:5]:
        c0 = job["candidates"][0] if job["candidates"] else None
        if c0:
            print(
                f"  R2={job['r2']} C2={job['c2']} ({job['label']}) "
                f"→ {job['candidate_count']} cands  hint[0] Δ2={c0['delta2']:,} Q={c0['q_hex'][:20]}…"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
