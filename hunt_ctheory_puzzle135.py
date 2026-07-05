#!/usr/bin/env python3
"""
Full C-Theory hunt for Bitcoin puzzle #135.

Phases 0–2: FUSED R2 window (+ TRAILING hint) → (R2, C2, Δ2) → R1
Phase 3: Wrapped CT multi-target kangaroo on D1 (pubkey-known)
"""

from __future__ import annotations

import argparse
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from kangaroo_solver.ctheory import (
    C1_VALUES,
    C2_VALUES,
    decompose_level1,
    decompose_level2,
    fused_r2,
    r2_search_window,
    s3_deterministic,
)
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.wrapped_kangaroo import d1_kangaroo, wrapped_ct_kangaroo

TRAILING_138 = 0x677C41C59A37363851BBA21A2DB1A8EB95
LOG_PATH = Path("output/ctheory135_hunt.log")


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


def delta2_samples(r2: int, stride: int) -> list[int]:
    limit = r2 * r2
    samples = list(range(0, limit, max(1, stride)))
    for ratio in (0.09, 0.34, 0.66, 0.84, 0.93, 0.99):
        d = int(ratio * limit)
        if d not in samples:
            samples.append(d)
    return sorted(samples)


def build_jobs(
    r2_list: list[int],
    pub: str,
    lo: int,
    hi: int,
    window: int,
    max_steps: int,
    try_d1: bool,
    delta2_stride: int,
    priority_trailing: bool,
) -> list[tuple]:
    jobs: list[tuple] = []
    slot_id = 0

    def add(r2: int, c2: int, delta2: int, prio: int) -> None:
        nonlocal slot_id
        jobs.append((prio, (r2, c2, delta2, pub, lo, hi, window, max_steps, try_d1, slot_id)))
        slot_id += 1

    if priority_trailing:
        tr2, tc2, td2 = trailing_r2_hint()
        for dc in (-5000, 0, 5000):
            add(tr2, tc2, max(0, td2 + dc), 0)
        for c2 in C2_VALUES:
            if c2 != tc2:
                add(tr2, c2, td2, 1)

    stride = delta2_stride if delta2_stride > 0 else 0
    for r2 in r2_list:
        s = stride if stride > 0 else r2
        for c2 in C2_VALUES:
            for delta2 in delta2_samples(r2, s):
                add(r2, c2, delta2, 10 + r2)

    jobs.sort(key=lambda x: x[0])
    return [j[1] for j in jobs]


def hunt_slot(args: tuple) -> dict:
    r2, c2, delta2, pub, lo, hi, window, max_steps, try_d1, slot_id = args
    r1 = r2**3 + c2 * r2**2 + delta2
    if not r1_feasible(r1, lo, hi):
        return {"slot": slot_id, "status": "skip_infeasible"}

    t0 = time.time()
    for c1 in C1_VALUES:
        hit = wrapped_ct_kangaroo(
            pub,
            r1,
            c1,
            window=window,
            max_wild_steps=max_steps,
            seed=(r2 << 20) ^ (c2 << 10) ^ delta2 ^ (c1 << 2),
            range_min=lo,
            range_max=hi,
        )
        if hit:
            return {
                "slot": slot_id,
                "status": "SOLVED",
                "k": hit.private_key,
                "r2": r2,
                "c2": c2,
                "delta2": delta2,
                "r1": r1,
                "c1": hit.c1,
                "ewrap": hit.ewrap,
                "elapsed": time.time() - t0,
            }

        if try_d1:
            base = r1**3 + c1 * r1 * r1
            d1_lo = max(0, lo - base)
            d1_hi = min(r1 * r1 - 1, hi - base)
            if 0 < d1_hi - d1_lo + 1 <= (1 << 36):
                k = d1_kangaroo(pub, r1, c1, d1_lo, d1_hi, max_wild_steps=max_steps)
                if k:
                    return {
                        "slot": slot_id,
                        "status": "SOLVED",
                        "k": k,
                        "r2": r2,
                        "c2": c2,
                        "delta2": delta2,
                        "r1": r1,
                        "c1": c1,
                        "method": "d1_kangaroo",
                        "elapsed": time.time() - t0,
                    }

    return {
        "slot": slot_id,
        "status": "miss",
        "r2": r2,
        "c2": c2,
        "delta2": delta2,
        "r1": r1,
        "elapsed": time.time() - t0,
    }


def run_full_hunt(
    *,
    workers: int = 4,
    r2_pct: float = 0.02,
    delta2_stride: int = 0,
    window: int = 7,
    max_steps: int = 10_000_000,
    include_trailing: bool = True,
    try_d1: bool = False,
    max_slots: int | None = None,
) -> int | None:
    target = get_puzzle(135)
    if not target or not target.public_key:
        raise SystemExit("puzzle #135 missing pubkey")

    pub = target.public_key
    lo, hi = target.range_min, target.range_max
    tr2, tc2, td2 = trailing_r2_hint()

    log("=" * 72)
    log("C-THEORY FULL HUNT — PUZZLE #135")
    log("=" * 72)
    log(f"pubkey     : {pub}")
    log(f"S3         : {s3_deterministic(135)}")
    log(f"FUSED R2   : {fused_r2(135):.1f}")
    log(f"TRAILING→  : R2={tr2} C2={tc2} Δ2={td2}")
    log(f"workers    : {workers}  max_steps={max_steps:,}  window={window}")

    r2_list = build_r2_list(135, r2_pct, include_trailing)
    log(f"R2 count   : {len(r2_list)}  [{r2_list[0]}..{r2_list[-1]}]")

    jobs = build_jobs(
        r2_list, pub, lo, hi, window, max_steps, try_d1, delta2_stride, include_trailing
    )
    if max_slots:
        jobs = jobs[:max_slots]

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

            if done % 25 == 0 or done == len(jobs):
                elapsed = time.time() - t0
                log(
                    f"[{done:,}/{len(jobs):,}] {done/elapsed:.2f} slots/s  "
                    f"r2={res.get('r2')} Δ2={res.get('delta2')} {res['status']} "
                    f"({res.get('elapsed', 0):.1f}s)"
                )

    log(f"\nFull hunt miss — {len(jobs):,} slots in {time.time()-t0:.1f}s")
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--r2-pct", type=float, default=0.02)
    ap.add_argument("--delta2-stride", type=int, default=0)
    ap.add_argument("--window", type=int, default=7)
    ap.add_argument("--max-steps", type=int, default=10_000_000)
    ap.add_argument("--no-trailing", action="store_true")
    ap.add_argument("--try-d1", action="store_true")
    ap.add_argument("--max-slots", type=int, default=None)
    args = ap.parse_args()

    k = run_full_hunt(
        workers=args.workers,
        r2_pct=args.r2_pct,
        delta2_stride=args.delta2_stride,
        window=args.window,
        max_steps=args.max_steps,
        include_trailing=not args.no_trailing,
        try_d1=args.try_d1,
        max_slots=args.max_slots,
    )
    return 0 if k else 1


if __name__ == "__main__":
    raise SystemExit(main())
