#!/usr/bin/env python3
"""
Checkpointed C-Theory solver for puzzle #135.

Pipeline: S3 R2 lattice → Phase 2 Δ2 scan → Phase 3 D1 kangaroo (GPU for N≥130).

Usage:
  python3 solve_puzzle135.py --tier focus --workers 32
  python3 solve_puzzle135.py --resume
"""

from __future__ import annotations

import argparse
import json
import math
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from kangaroo_solver.ctheory import phase3_mode, s3_deterministic, fused_r2, d1_kangaroo_required_ops
from kangaroo_solver.fast_ec import backend_name
from kangaroo_solver.kangaroo import warmup_kangaroo
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.research import trailing_decomp
from kangaroo_solver.wrapped_export import build_minimal_slots, build_wrapped_slots, manifest_summary
from kangaroo_solver.wrapped_kangaroo import phase3_search, wrapped_ct_kangaroo, d1_kangaroo

CHECKPOINT = Path("output/solve135_checkpoint.json")
SOLUTION = Path("output/SOLVED.txt")
LOG = Path("output/solve135.log")

TIERS = {"minimal": -1.0, "focus": 0.0, "quick": 0.01, "normal": 0.03, "wide": 0.05}


def log(msg: str) -> None:
    print(msg, flush=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(msg + "\n")


def load_checkpoint() -> set[int]:
    if not CHECKPOINT.exists():
        return set()
    data = json.loads(CHECKPOINT.read_text())
    return set(data.get("done", []))


def save_checkpoint(done: set[int], tier: str) -> None:
    CHECKPOINT.parent.mkdir(parents=True, exist_ok=True)
    CHECKPOINT.write_text(json.dumps({"tier": tier, "done": sorted(done)}, indent=2))


def write_solution(slot: dict, k: int, c1: int, ewrap: int) -> None:
    SOLUTION.write_text(
        f"puzzle=135\nprivate_key={k:064x}\naddress={slot['address']}\n"
        f"method={slot.get('phase3_mode', 'phase3')}\n"
        f"slot_id={slot['id']}\nr2={slot['r2']}\nc2={slot['c2']}\n"
        f"delta2={slot['delta2']}\nr1={slot['r1']}\nc1={c1}\newrap={ewrap}\n"
    )
    Path("output/solution_puzzle135_ctheory.txt").write_text(SOLUTION.read_text())


def run_slot(args: tuple) -> dict:
    slot, max_steps_override = args
    warmup_kangaroo()
    t0 = time.time()
    mode = slot.get("phase3_mode") or phase3_mode(slot["r1"], 135, slot["window"])
    steps = max_steps_override or slot["max_steps"]

    if mode == "d1":
        required = d1_kangaroo_required_ops(slot["r1"])
        if steps < required // 100:
            return {
                "status": "skip_gpu",
                "slot": slot,
                "elapsed": time.time() - t0,
                "note": f"d1 needs ~2^{math.log2(required):.0f} ops; CPU cap useless",
            }
        for c1 in (slot["c1"],):
            full_lo, full_hi = 0, slot["r1"] * slot["r1"] - 1
            k = d1_kangaroo(
                slot["pubkey"], slot["r1"], c1, full_lo, full_hi,
                max_wild_steps=steps, seed=slot["seed"],
            )
            if k is not None:
                return {
                    "status": "SOLVED", "k": k, "c1": c1, "ewrap": 0,
                    "slot": slot, "elapsed": time.time() - t0,
                }
    else:
        hit = wrapped_ct_kangaroo(
            slot["pubkey"], slot["r1"], slot["c1"],
            window=slot["window"], span=slot["span"],
            max_wild_steps=steps, seed=slot["seed"],
            range_min=slot["range_min"], range_max=slot["range_max"],
        )
        if hit:
            return {
                "status": "SOLVED", "k": hit.private_key, "c1": hit.c1,
                "ewrap": hit.ewrap, "slot": slot, "elapsed": time.time() - t0,
            }

    # fallback: full phase3_search tries all C1
    hit = phase3_search(
        slot["pubkey"], slot["r1"], slot["range_min"], slot["range_max"],
        max_wild_steps=steps, seed=slot["seed"], window=slot["window"], n=135,
    )
    if hit:
        k, c1, ewrap = hit
        return {
            "status": "SOLVED", "k": k, "c1": c1, "ewrap": ewrap,
            "slot": slot, "elapsed": time.time() - t0,
        }

    return {"status": "miss", "slot": slot, "elapsed": time.time() - t0}


def solve(
    *,
    tier: str,
    workers: int,
    max_slots: int | None,
    resume: bool,
    max_steps: int | None,
) -> int | None:
    if tier == "minimal":
        slots = build_minimal_slots(135)
    else:
        r2_pct = TIERS[tier]
        slots = build_wrapped_slots(
            135, r2_pct,
            delta2_mode="strategic" if tier in ("minimal", "focus") else "auto",
            max_slots=max_slots,
        )
    done = load_checkpoint() if resume else set()
    tr2, tc2, td2 = trailing_decomp()

    log("=" * 72)
    log("C-THEORY SOLVER — PUZZLE #135")
    log("=" * 72)
    log(f"backend={backend_name()}  tier={tier}  slots={len(slots)}  workers={workers}")
    log(f"S3={s3_deterministic(135)}  FUSED={fused_r2(135):.1f}")
    log(f"TRAILING R2={tr2} C2={tc2} Δ2={td2}")
    log(f"checkpoint: {len(done)} done")

    pending = [s for s in slots if s["id"] not in done]
    log(f"pending: {len(pending)}")

    t0 = time.time()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = [(s, max_steps) for s in pending]
        futures = {pool.submit(run_slot, j): j[0] for j in jobs}
        completed = 0
        for fut in as_completed(futures):
            completed += 1
            res = fut.result()
            slot = res["slot"]
            done.add(slot["id"])
            save_checkpoint(done, tier)

            if res["status"] == "skip_gpu":
                log(
                    f"[{completed}/{len(pending)}] id={slot['id']} "
                    f"SKIP d1 (needs GPU) R2={slot['r2']} Δ2={slot['delta2']}"
                )
                continue

            if res["status"] == "SOLVED":
                write_solution(slot, res["k"], res["c1"], res["ewrap"])
                log(f"\n*** SOLVED *** k={res['k']:#x}")
                log(f"  slot={slot['id']} R2={slot['r2']} C2={slot['c2']} C1={res['c1']}")
                log(f"  mode={slot.get('phase3_mode')} elapsed={res['elapsed']:.1f}s")
                pool.shutdown(wait=False, cancel_futures=True)
                return res["k"]

            if completed % 3 == 0 or completed == len(pending):
                log(
                    f"[{completed}/{len(pending)}] id={slot['id']} "
                    f"mode={slot.get('phase3_mode')} ops≈2^{slot.get('wrapped_ops_bits')} "
                    f"miss ({res['elapsed']:.1f}s)"
                )

    log(f"\nNo solution — {len(pending)} slots in {time.time()-t0:.1f}s")
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tier", choices=TIERS, default="focus")
    ap.add_argument("--workers", type=int, default=None)
    ap.add_argument("--max-slots", type=int, default=None)
    ap.add_argument("--max-steps", type=int, default=None)
    ap.add_argument("--resume", action="store_true")
    args = ap.parse_args()

    workers = args.workers or max(1, os.cpu_count() or 4)
    k = solve(
        tier=args.tier,
        workers=workers,
        max_slots=args.max_slots,
        resume=args.resume,
        max_steps=args.max_steps,
    )
    return 0 if k else 1


if __name__ == "__main__":
    raise SystemExit(main())
