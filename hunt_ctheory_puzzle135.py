#!/usr/bin/env python3
"""
C-Theory hunt for puzzle #135 — CPU-optimized (research-backed priorities).

Tiers:
  focus  — TRAILING + model anchors only (~16 slots)
  quick  — TRAILING + FUSED ±1% (~1.9k slots)
  normal — TRAILING + FUSED ±3% + band ±100 (~5.4k slots)  [default]
  wide   — TRAILING + FUSED ±5% + band ±200 (~9.4k slots)

Search order from distinguished-kangaroo backtest (82 keys):
  TRAILING R2 first, then FUSED / pn_weighted / linreg anchors,
  C2 order (0,2,1) for N≥105, deep Δ2 probes on top slots.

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
    s3_deterministic,
)
from kangaroo_solver.fast_ec import backend_name
from kangaroo_solver.kangaroo import warmup_kangaroo
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.research import (
    build_research_jobs,
    delta2_candidates,
    trailing_decomp,
)
from kangaroo_solver.wrapped_kangaroo import phase3_search

LOG_PATH = Path("output/ctheory135_hunt.log")

TIERS = {
    "focus": 0.0,
    "quick": 0.01,
    "normal": 0.03,
    "wide": 0.05,
}


def log(msg: str) -> None:
    print(msg, flush=True)
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a") as f:
        f.write(msg + "\n")


def r1_feasible(r1: int, lo: int, hi: int) -> bool:
    r1c = r1**3
    return not (r1c + 2 * r1 * r1 + (r1 * r1 - 1) < lo or r1c > hi)


def slot_has_feasible_delta(
    r2: int, c2: int, hint: int | None, deep: bool, lo: int, hi: int,
) -> bool:
    for delta2 in delta2_candidates(r2, c2, lo, hi, hint=hint, deep=deep):
        r1 = r2**3 + c2 * r2**2 + delta2
        if r1_feasible(r1, lo, hi):
            return True
    return False


def _worker_init() -> None:
    warmup_kangaroo()


def hunt_slot(args: tuple) -> dict:
    slot_id, r2, c2, delta2_hint, deep, pub, lo, hi, window, max_steps, auto_steps = args
    t0 = time.time()

    for delta2 in delta2_candidates(
        r2, c2, lo, hi, hint=delta2_hint, deep=deep,
    ):
        r1 = r2**3 + c2 * r2**2 + delta2
        if not r1_feasible(r1, lo, hi):
            continue

        steps = max_steps
        if auto_steps:
            _, steps = phase3_cpu_budget(r1, window)

        hit = phase3_search(
            pub, r1, lo, hi,
            max_wild_steps=steps,
            seed=(r2 << 20) ^ (c2 << 10) ^ delta2,
            use_wrapped=True,
            window=window,
            n=135,
        )
        if hit:
            k, c1, _ = hit
            return {
                "slot": slot_id, "status": "SOLVED", "k": k,
                "r2": r2, "c2": c2, "delta2": delta2, "r1": r1, "c1": c1,
                "elapsed": time.time() - t0,
            }

    return {
        "slot": slot_id, "status": "miss",
        "r2": r2, "c2": c2, "delta2": delta2_hint,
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
) -> int | None:
    target = get_puzzle(135)
    if not target or not target.public_key:
        raise SystemExit("puzzle #135 missing pubkey")

    workers = workers or max(1, os.cpu_count() or 4)
    pub = target.public_key
    lo, hi = target.range_min, target.range_max
    tr2, tc2, td2 = trailing_decomp()

    log("=" * 72)
    log("C-THEORY HUNT v5 CPU — PUZZLE #135 (research priorities)")
    log("=" * 72)
    log(f"pubkey     : {pub}")
    log(f"EC backend : {backend_name()}")
    log(f"S3         : {s3_deterministic(135)}")
    log(f"FUSED R2   : {fused_r2(135):.1f}")
    log(f"TRAILING→  : R2={tr2} C2={tc2} Δ2={td2}")
    log(f"workers    : {workers}  window={window}")
    log(f"r2_pct     : {r2_pct}  auto_steps={auto_steps}  max_steps={max_steps}")

    slot_jobs = build_research_jobs(
        135, r2_pct,
        include_trailing=include_trailing,
        trailing_only=trailing_only,
    )
    if max_slots:
        slot_jobs = slot_jobs[:max_slots]

    jobs: list[tuple] = []
    skipped = 0
    for i, (prio, r2, c2, hint, deep) in enumerate(slot_jobs):
        if not slot_has_feasible_delta(r2, c2, hint, deep, lo, hi):
            skipped += 1
            continue
        jobs.append((len(jobs), r2, c2, hint, deep, pub, lo, hi, window, max_steps, auto_steps))

    log(f"Total slots: {len(jobs):,}  (research-ordered, {skipped} infeasible skipped)")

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
                    f"[{done:,}/{len(jobs):,}] {rate:.3f} slots/s  "
                    f"r2={res.get('r2')} c2={res.get('c2')} "
                    f"{res['status']} ({res.get('elapsed', 0):.1f}s)"
                )

    log(f"\nHunt miss — {len(jobs):,} slots in {time.time()-t0:.1f}s")
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tier", choices=TIERS, default="normal")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--r2-pct", type=float, default=None)
    ap.add_argument("--window", type=int, default=7)
    ap.add_argument("--max-steps", type=int, default=None)
    ap.add_argument("--no-auto-steps", action="store_true")
    ap.add_argument("--trailing-only", action="store_true", help="TRAILING hints only (~7 slots)")
    ap.add_argument("--no-trailing", action="store_true")
    ap.add_argument("--max-slots", type=int, default=None)
    args = ap.parse_args()

    r2_pct = args.r2_pct if args.r2_pct is not None else TIERS[args.tier]

    k = run_full_hunt(
        workers=args.workers,
        r2_pct=r2_pct,
        window=args.window,
        max_steps=args.max_steps,
        auto_steps=not args.no_auto_steps,
        include_trailing=not args.no_trailing,
        trailing_only=args.trailing_only,
        max_slots=args.max_slots,
    )
    return 0 if k else 1


if __name__ == "__main__":
    raise SystemExit(main())
