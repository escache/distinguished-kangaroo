#!/usr/bin/env python3
"""
C-Theory hunt for puzzle #135 — S3 lattice + Phase 2 Δ2 scan + Phase 3.

Pipeline:
  Phase 0/1: S3 level-3 R2 = S3³ + γ3·S3² + δ3  (backtest: 81/82 exact)
  Phase 2:   enumerate feasible Δ2 ∈ [0, R2²) per (R2, C2) — integer scan
  Phase 3:   D1 kangaroo on validated R1 (GPU for N≥130)

Tiers:
  focus  — FUSED ±3% + S3 anchors, strategic Δ2 (GPU default, 96 slots)
  quick  — S3 + FUSED ±1%
  normal — S3 + FUSED ±3%  [same window as focus; full Δ2 stride]
  wide   — S3 + FUSED ±5%

Install: pip install coincurve
"""

from __future__ import annotations

import argparse
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from kangaroo_solver.ctheory import (
    fused_r2,
    phase3_cpu_budget,
    phase3_mode,
    d1_kangaroo_required_ops,
    s3_deterministic,
)
from kangaroo_solver.fast_ec import backend_name
from kangaroo_solver.kangaroo import warmup_kangaroo
from kangaroo_solver.phase2 import enumerate_feasible_delta2, phase2_stride_for_tier
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.research import (
    DEFAULT_DELTA2_HINTS_MAX,
    build_research_jobs,
    phase2_stride,
    strategic_delta2_hints,
    trailing_decomp,
    trailing_level3,
)
from kangaroo_solver.wrapped_kangaroo import phase3_search

LOG_PATH = Path("output/ctheory135_hunt.log")

TIERS = {
    "focus": 0.03,
    "quick": 0.01,
    "normal": 0.03,
    "wide": 0.05,
}

STRATEGIC_TIERS = frozenset({"focus", "minimal"})


def log(msg: str) -> None:
    print(msg, flush=True)
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a") as f:
        f.write(msg + "\n")


def _worker_init() -> None:
    warmup_kangaroo()


def hunt_slot(args: tuple) -> dict:
    (
        slot_id, r2, c2, label, r2_pct, pub, lo, hi, window,
        max_steps, auto_steps, max_phase3_per_job, hints_only,
    ) = args
    t0 = time.time()
    stride = phase2_stride(135, r2, r2_pct)
    phase3_runs = 0
    hints = strategic_delta2_hints(r2, c2, lo, hi, 135)

    for delta2, r1 in enumerate_feasible_delta2(
        r2, c2, lo, hi,
        stride=stride,
        hints=hints,
        hints_only=hints_only,
        max_results=max_phase3_per_job,
    ):
        steps = max_steps
        if auto_steps:
            _, steps = phase3_cpu_budget(r1, window)

        if phase3_mode(r1, 135, window) == "d1":
            req = d1_kangaroo_required_ops(r1)
            if (steps or 0) < req // 100:
                phase3_runs += 1
                continue  # CPU cannot run D1; try next strategic Δ2 hint

        hit = phase3_search(
            pub, r1, lo, hi,
            max_wild_steps=steps,
            seed=(r2 << 20) ^ (c2 << 10) ^ delta2,
            use_wrapped=True,
            window=window,
            n=135,
        )
        phase3_runs += 1
        if hit:
            k, c1, _ = hit
            return {
                "slot": slot_id, "status": "SOLVED", "k": k,
                "r2": r2, "c2": c2, "delta2": delta2, "r1": r1, "c1": c1,
                "phase3_runs": phase3_runs, "phase2_stride": stride,
                "elapsed": time.time() - t0,
            }
        if max_phase3_per_job and phase3_runs >= max_phase3_per_job:
            break

    return {
        "slot": slot_id, "status": "miss",
        "r2": r2, "c2": c2, "label": label,
        "phase3_runs": phase3_runs, "phase2_stride": stride,
        "elapsed": time.time() - t0,
    }


def run_full_hunt(
    *,
    workers: int | None = None,
    r2_pct: float = 0.03,
    window: int = 7,
    max_steps: int | None = None,
    auto_steps: bool = True,
    include_trailing: bool = True,
    trailing_only: bool = False,
    max_slots: int | None = None,
    max_phase3_per_job: int | None = DEFAULT_DELTA2_HINTS_MAX,
    hints_only: bool = True,
    export_only: bool = False,
) -> int | None:
    target = get_puzzle(135)
    if not target or not target.public_key:
        raise SystemExit("puzzle #135 missing pubkey")

    if export_only:
        from export_ctheory_gpu_d1 import _build_slots
        from kangaroo_solver.gpu_cost import estimate_batch

        tier = "focus" if r2_pct <= 0.03 else ("quick" if r2_pct <= 0.01 else "normal")
        slots = _build_slots(
            tier,
            max_slots or 96,
            max_phase3_per_job or DEFAULT_DELTA2_HINTS_MAX,
            include_trailing=include_trailing,
        )
        d1 = [s for s in slots if s.get("phase3_mode") == "d1"]
        cost = estimate_batch([s["r1"] for s in d1])
        log(f"Export-only: {len(d1)} GPU D1 slots (tier={tier}, trailing={'on' if include_trailing else 'off'})")
        log(f"  wall≈{cost.get('wall_hours')}h  cost≈${cost.get('cost_usd')}")
        flag = "" if include_trailing else " --no-trailing"
        log(f"  Run: python3 export_ctheory_gpu_d1.py --tier {tier}{flag} && bash vultr/run_gpu_d1_batch.sh")
        return None

    workers = workers or max(1, os.cpu_count() or 4)
    pub = target.public_key
    lo, hi = target.range_min, target.range_max
    tr2, tc2, td2 = trailing_decomp()
    s3, tg3, td3, _ = trailing_level3()

    log("=" * 72)
    log("C-THEORY HUNT v6 — PUZZLE #135 (S3 + Phase 2 Δ2 + Phase 3)")
    log("=" * 72)
    log(f"pubkey     : {pub}")
    log(f"EC backend : {backend_name()}")
    log(f"S3         : {s3_deterministic(135)}")
    log(f"FUSED R2   : {fused_r2(135):.1f}")
    if include_trailing:
        log(f"TRAILING→  : R2={tr2} C2={tc2} Δ2={td2} (S3 γ3={tg3} δ3={td3})")
    else:
        log("TRAILING   : excluded (--no-trailing)")
    log(f"workers    : {workers}  window={window}")
    log(f"r2_pct     : {r2_pct}  phase2_stride={phase2_stride_for_tier(tr2, r2_pct)}")

    slot_jobs = build_research_jobs(
        135, r2_pct,
        include_trailing=include_trailing,
        trailing_only=trailing_only,
    )
    if max_slots:
        slot_jobs = slot_jobs[:max_slots]

    jobs: list[tuple] = [
        (
            i, r2, c2, label, r2_pct, pub, lo, hi, window,
            max_steps, auto_steps, max_phase3_per_job, hints_only,
        )
        for i, (prio, r2, c2, label) in enumerate(slot_jobs)
    ]

    log(f"Phase 1 jobs: {len(jobs):,} (R2,C2) pairs — up to {max_phase3_per_job} strategic Δ2 hints each")
    if max_phase3_per_job and max_phase3_per_job > 1:
        tr2, tc2, td2 = trailing_decomp()
        th = strategic_delta2_hints(tr2, tc2, lo, hi, 135)
        log(f"TRAILING hints ({len(th)}): Δ2={td2:,} in set={td2 in th}")
        log("Note: N≥135 Phase 3 needs GPU D1 kangaroo (~2^47 ops/slot); CPU enumerates hints only")

    t0 = time.time()
    done = 0
    with ProcessPoolExecutor(max_workers=workers, initializer=_worker_init) as pool:
        futures = {pool.submit(hunt_slot, j): j for j in jobs}
        for fut in as_completed(futures):
            done += 1
            res = fut.result()
            if res["status"] == "SOLVED":
                k = res["k"]
                log("\n*** SOLVED puzzle #135 ***")
                log(f"  k      = {k:#x}")
                log(f"  R2     = {res['r2']}  C2={res['c2']}  Δ2={res['delta2']}")
                log(f"  R1     = {res['r1']}  C1={res['c1']}")
                sol = Path("output/solution_puzzle135_ctheory.txt")
                sol.write_text(
                    f"puzzle=135\nprivate_key={k:064x}\naddress={target.address}\n"
                    f"r2={res['r2']}\nc2={res['c2']}\ndelta2={res['delta2']}\n"
                    f"r1={res['r1']}\nc1={res['c1']}\n"
                )
                pool.shutdown(wait=False, cancel_futures=True)
                return k

            if done % 5 == 0 or done == len(jobs):
                elapsed = time.time() - t0
                rate = done / elapsed if elapsed > 0 else 0
                log(
                    f"[{done:,}/{len(jobs):,}] {rate:.3f} jobs/s  "
                    f"r2={res.get('r2')} c2={res.get('c2')} "
                    f"p3runs={res.get('phase3_runs')} stride={res.get('phase2_stride')} "
                    f"{res['status']} ({res.get('elapsed', 0):.1f}s)"
                )

    log(f"\nHunt miss — {len(jobs):,} jobs in {time.time()-t0:.1f}s")
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tier", choices=TIERS, default="normal")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--r2-pct", type=float, default=None)
    ap.add_argument("--window", type=int, default=7)
    ap.add_argument("--max-steps", type=int, default=None)
    ap.add_argument("--no-auto-steps", action="store_true")
    ap.add_argument("--trailing-only", action="store_true", help="TRAILING (R2,C2) jobs only")
    ap.add_argument("--no-trailing", action="store_true")
    ap.add_argument("--max-slots", type=int, default=None)
    ap.add_argument(
        "--max-phase3-per-job", type=int, default=DEFAULT_DELTA2_HINTS_MAX,
        help="Strategic Δ2 hints per (R2,C2) before Phase 3 (default 16)",
    )
    ap.add_argument(
        "--export-only", action="store_true",
        help="Print GPU slot plan and exit (no CPU hunt)",
    )
    args = ap.parse_args()

    r2_pct = args.r2_pct if args.r2_pct is not None else TIERS[args.tier]
    hints_only = args.tier in STRATEGIC_TIERS or r2_pct <= 0.0

    k = run_full_hunt(
        workers=args.workers,
        r2_pct=r2_pct,
        window=args.window,
        max_steps=args.max_steps,
        auto_steps=not args.no_auto_steps,
        include_trailing=not args.no_trailing,
        trailing_only=args.trailing_only,
        max_slots=args.max_slots,
        max_phase3_per_job=args.max_phase3_per_job,
        hints_only=hints_only,
        export_only=args.export_only,
    )
    return 0 if k or args.export_only else 1


if __name__ == "__main__":
    raise SystemExit(main())
