#!/usr/bin/env python3
"""
C-Theory hunt for puzzle #135 — CPU-optimized.

Tiers:
  quick  — TRAILING + FUSED ±1% (~570 slots)
  normal — TRAILING + FUSED ±3% (~5,600 slots)  [default]
  wide   — TRAILING + FUSED ±5% (~9,400 slots)

Install: pip install coincurve
"""

from __future__ import annotations

import argparse
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from kangaroo_solver.ctheory import (
    C2_VALUES,
    decompose_level1,
    decompose_level2,
    estimate_delta2,
    fused_r2,
    phase3_cpu_budget,
    r2_search_window,
    s3_deterministic,
)
from kangaroo_solver.fast_ec import backend_name
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.wrapped_kangaroo import phase3_search

TRAILING_138 = 0x677C41C59A37363851BBA21A2DB1A8EB95
LOG_PATH = Path("output/ctheory135_hunt.log")

TIERS = {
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


def trailing_r2_hint() -> tuple[int, int, int]:
    r1, _, _ = decompose_level1(TRAILING_138)
    return decompose_level2(r1)


def build_r2_list(n: int, r2_pct: float, include_trailing: bool) -> list[int]:
    _, r2_lo, r2_hi = r2_search_window(n, r2_pct)
    r2s = list(range(r2_lo, r2_hi + 1))
    if include_trailing:
        tr2, _, _ = trailing_r2_hint()
        for r in range(tr2 - 200, tr2 + 201):
            if r > 0:
                r2s.append(r)
    return sorted(set(r2s))


def build_slot_jobs(
    r2_list: list[int],
    *,
    include_trailing: bool,
    trailing_only: bool,
) -> list[tuple[int, int, int, int | None]]:
    jobs: list[tuple[int, int, int, int | None]] = []
    tr2, tc2, td2 = trailing_r2_hint()

    if include_trailing:
        jobs.append((0, tr2, tc2, td2))
        for c2 in C2_VALUES:
            if c2 != tc2:
                jobs.append((1, tr2, c2, td2))
        for dc in (-2000, -1000, 1000, 2000):
            jobs.append((2, tr2, tc2, max(0, td2 + dc)))

    if trailing_only:
        jobs.sort(key=lambda x: x[0])
        return jobs

    fused, _, _ = r2_search_window(135, 0.03)
    fused_i = int(fused)
    seen: set[tuple[int, int]] = set()

    for r2 in r2_list:
        for c2 in C2_VALUES:
            key = (r2, c2)
            if key in seen:
                continue
            seen.add(key)
            dist = abs(r2 - fused_i)
            prio = 10 + dist
            hint = td2 if r2 == tr2 and c2 == tc2 else None
            jobs.append((prio, r2, c2, hint))

    jobs.sort(key=lambda x: x[0])
    return jobs


def hunt_slot(args: tuple) -> dict:
    slot_id, r2, c2, delta2_hint, pub, lo, hi, window, max_steps, auto_steps = args
    t0 = time.time()

    if delta2_hint is not None:
        delta2 = delta2_hint
    else:
        delta2 = estimate_delta2(r2, c2, lo, hi)

    r1 = r2**3 + c2 * r2**2 + delta2
    if not r1_feasible(r1, lo, hi):
        return {
            "slot": slot_id, "status": "skip_infeasible",
            "r2": r2, "c2": c2, "delta2": delta2,
            "elapsed": time.time() - t0,
        }

    steps = max_steps
    if auto_steps:
        _, steps = phase3_cpu_budget(r1, window)

    hit = phase3_search(
        pub, r1, lo, hi,
        max_wild_steps=steps,
        seed=(r2 << 20) ^ (c2 << 10) ^ delta2,
        use_wrapped=True,
        window=window,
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
        "r2": r2, "c2": c2, "delta2": delta2, "r1": r1,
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
    tr2, tc2, td2 = trailing_r2_hint()

    log("=" * 72)
    log("C-THEORY HUNT v3 CPU — PUZZLE #135")
    log("=" * 72)
    log(f"pubkey     : {pub}")
    log(f"EC backend : {backend_name()}")
    log(f"S3         : {s3_deterministic(135)}")
    log(f"FUSED R2   : {fused_r2(135):.1f}")
    log(f"TRAILING→  : R2={tr2} C2={tc2} Δ2={td2}")
    log(f"workers    : {workers}  window={window}")
    log(f"r2_pct     : {r2_pct}  auto_steps={auto_steps}  max_steps={max_steps}")

    r2_list = build_r2_list(135, r2_pct, include_trailing)
    log(f"R2 count   : {len(r2_list)}  [{r2_list[0]}..{r2_list[-1]}]")

    slot_jobs = build_slot_jobs(r2_list, include_trailing=include_trailing, trailing_only=trailing_only)
    if max_slots:
        slot_jobs = slot_jobs[:max_slots]

    jobs = [
        (i, r2, c2, hint, pub, lo, hi, window, max_steps, auto_steps)
        for i, (prio, r2, c2, hint) in enumerate(slot_jobs)
    ]
    log(f"Total slots: {len(jobs):,}")

    t0 = time.time()
    done = 0
    with ProcessPoolExecutor(max_workers=workers) as pool:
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
    ap.add_argument("--trailing-only", action="store_true", help="TRAILING hints only (~6 slots)")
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
