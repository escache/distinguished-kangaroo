#!/usr/bin/env python3
"""
Run full C-Theory #135 implementation pipeline.

Steps:
  1. Self-test (puzzle #130)
  2. Export hunt manifest (GPU D1 for N≥130, Wrapped CT for lower tiers)
  3. Parallel hunt OR full CPU hunt (smoke only at N=135 — real solve needs GPU)
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from kangaroo_solver.confidence import log_tier_guidance, recommend_tier
from kangaroo_solver.fast_ec import backend_name
from kangaroo_solver.gpu_cost import estimate_batch
from kangaroo_solver.puzzle_db import get_puzzle

LOG = Path("output/ctheory_run.log")


def log(msg: str) -> None:
    print(msg, flush=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(msg + "\n")


def step_self_test() -> bool:
    log("=== Step 1: self-test ===")
    r = subprocess.run(
        [sys.executable, "analyze_ctheory_puzzle135.py", "--self-test"],
        cwd=Path.cwd(),
    )
    return r.returncode == 0


def step_export(max_configs: int, tier: str = "focus", *, include_trailing: bool = True) -> Path:
    """Export manifest. #135 uses GPU D1 (~2^47/slot), not Wrapped CT."""
    trail_flag = [] if include_trailing else ["--no-trailing"]
    if tier == "minimal":
        log(f"=== Step 2: export GPU D1 manifest (tier=minimal, 1 slot) ===")
        script = "export_ctheory_gpu_d1.py"
        cmd = [sys.executable, script, "--tier", "minimal", "-o", "output/ctheory_gpu_d1", *trail_flag]
    elif tier in ("focus", "quick", "normal", "wide"):
        log(f"=== Step 2: export GPU D1 manifest (tier={tier}, max={max_configs}) ===")
        script = "export_ctheory_gpu_d1.py"
        cmd = [
            sys.executable,
            script,
            "--tier",
            tier,
            "--max-slots",
            str(max_configs),
            "-o",
            "output/ctheory_gpu_d1",
            *trail_flag,
        ]
    else:
        log(f"=== Step 2: export Wrapped CT manifest (tier={tier}) ===")
        script = "export_ctheory_wrapped.py"
        cmd = [
            sys.executable,
            script,
            "--tier",
            tier,
            "--max-slots",
            str(max_configs),
        ]
        return _run_export(cmd, Path("output/ctheory_wrapped/manifest.json"))

    manifest_path = Path("output/ctheory_gpu_d1/manifest.json")
    _run_export(cmd, manifest_path)
    data = json.loads(manifest_path.read_text())
    cost = data.get("cost_estimate", {})
    if cost:
        log(
            f"  GPU estimate: {data.get('count', 0)} slots, "
            f"~{cost.get('wall_hours', '?')}h wall, ~${cost.get('cost_usd', '?')} "
            f"({cost.get('gpus', 4)}× {cost.get('gpu', 'GPU')})"
        )
    log("  → Deploy: bash vultr/run_gpu_d1_batch.sh")
    return manifest_path


def _run_export(cmd: list[str], manifest_path: Path) -> Path:
    subprocess.run(cmd, check=True)
    return manifest_path


def _run_wrapped_slot(args: tuple) -> dict:
    idx, slot, solved_path = args
    t0 = time.time()
    from kangaroo_solver.wrapped_kangaroo import wrapped_ct_kangaroo

    hit = wrapped_ct_kangaroo(
        slot["pubkey"],
        slot["r1"],
        slot["c1"],
        window=slot["window"],
        span=slot["span"],
        max_wild_steps=slot["max_steps"],
        seed=slot["seed"],
        range_min=slot["range_min"],
        range_max=slot["range_max"],
    )
    elapsed = time.time() - t0
    if hit:
        return {
            "idx": idx,
            "status": "SOLVED",
            "k": hit.private_key,
            "c1": hit.c1,
            "slot": slot,
            "elapsed": elapsed,
        }
    return {"idx": idx, "status": "miss", "slot": slot, "elapsed": elapsed}


def step_wrapped_parallel(manifest: Path, *, workers: int, max_configs: int) -> int | None:
    log(f"=== Step 3: parallel Wrapped CT ({max_configs} slots, {workers} workers) ===")
    data = json.loads(manifest.read_text())
    target = get_puzzle(135)
    if not target:
        raise SystemExit("puzzle #135 missing")

    slots = data.get("slots") or data.get("configs", [])[:max_configs]
    if data.get("algorithm") == "d1_kangaroo":
        log("Manifest is GPU D1 — CPU wrapped hunt cannot complete Phase 3 at N=135.")
        r1s = [s["r1"] for s in slots[:max_configs]]
        cost = estimate_batch(r1s)
        log(f"  Need GPU: {len(r1s)} slots, ~2^{cost.get('ops_bits_per_slot')} ops/slot, "
            f"~${cost.get('cost_usd')} estimated")
        log("  Run: bash vultr/run_gpu_d1_batch.sh")
        return None

    log(f"EC backend: {backend_name()}")
    log(f"Slots: {len(slots)}  algorithm: wrapped_ct")

    t0 = time.time()
    solved = Path("output/solution_puzzle135_ctheory.txt")
    jobs = [(i, s, solved) for i, s in enumerate(slots[:max_configs])]

    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_run_wrapped_slot, j): j for j in jobs}
        done = 0
        for fut in as_completed(futures):
            done += 1
            res = fut.result()
            slot = res["slot"]
            if res["status"] == "SOLVED":
                k = res["k"]
                log("\n*** SOLVED puzzle #135 ***")
                log(f"  k   = {k:#x}")
                log(f"  R2  = {slot['r2']}  C2={slot['c2']}  C1={slot['c1']}")
                log(f"  R1  = {slot['r1']}  Δ2={slot['delta2']}")
                solved.write_text(
                    f"puzzle=135\nprivate_key={k:064x}\naddress={target.address}\n"
                    f"r2={slot['r2']}\nc2={slot['c2']}\ndelta2={slot['delta2']}\n"
                    f"r1={slot['r1']}\nc1={slot['c1']}\nmethod=wrapped_ct\n"
                )
                Path("output/SOLVED.txt").write_text(solved.read_text())
                pool.shutdown(wait=False, cancel_futures=True)
                return k

            if done % 5 == 0 or done == len(slots):
                log(
                    f"[{done}/{len(slots)}] R2={slot['r2']} C1={slot['c1']} "
                    f"miss ({res['elapsed']:.1f}s)"
                )

    log(f"Wrapped CT miss — {len(slots)} slots in {time.time()-t0:.1f}s")
    return None


def step_hunt(
    workers: int,
    r2_pct: float,
    max_steps: int,
    max_slots: int | None,
    *,
    include_trailing: bool = True,
) -> int | None:
    log("=== Step 3: full CPU hunt (smoke — D1 slots skip on CPU) ===")
    cmd = [
        sys.executable,
        "hunt_ctheory_puzzle135.py",
        "--workers",
        str(workers),
        "--r2-pct",
        str(r2_pct),
        "--max-steps",
        str(max_steps),
    ]
    if max_slots:
        cmd.extend(["--max-slots", str(max_slots)])
    if not include_trailing:
        cmd.append("--no-trailing")
    r = subprocess.run(cmd)
    if r.returncode == 0:
        sol = Path("output/solution_puzzle135_ctheory.txt")
        if sol.exists():
            return int(sol.read_text().split("private_key=")[1][:64], 16)
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--skip-self-test", action="store_true")
    ap.add_argument("--mode", choices=("phase3", "hunt", "both"), default="both")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--max-configs", type=int, default=50)
    ap.add_argument("--max-steps", type=int, default=5_000_000)
    ap.add_argument("--r2-pct", type=float, default=0.03)
    ap.add_argument("--max-slots", type=int, default=None)
    ap.add_argument(
        "--tier",
        choices=("minimal", "focus", "quick", "normal", "wide"),
        default=None,
        help="Export tier (default: focus for GPU hunt, see --goal)",
    )
    ap.add_argument(
        "--goal",
        choices=("gpu_hunt", "blind_backtest", "budget_smoke"),
        default="gpu_hunt",
        help="Tier selection when --tier omitted (confidence-backed)",
    )
    ap.add_argument("--export-only", action="store_true")
    ap.add_argument("--no-trailing", action="store_true", help="Exclude TRAILING_138 from hunt/export")
    args = ap.parse_args()
    if args.tier is None:
        args.tier = recommend_tier(goal=args.goal)

    include_trailing = not args.no_trailing

    log("=" * 72)
    log("C-THEORY #135 IMPLEMENTATION RUN")
    log("=" * 72)
    log(f"Tier: {args.tier}  (goal={args.goal})")
    log_tier_guidance(log_fn=log)

    if not args.skip_self_test:
        if not step_self_test():
            log("Self-test FAILED — aborting")
            return 1

    manifest = step_export(args.max_configs, tier=args.tier, include_trailing=include_trailing)
    if args.export_only:
        log("Export complete.")
        return 0

    k = None
    if args.mode in ("phase3", "both"):
        k = step_wrapped_parallel(
            manifest,
            workers=args.workers,
            max_configs=args.max_configs,
        )
        if k:
            return 0

    if args.mode in ("hunt", "both") and k is None:
        k = step_hunt(
            args.workers, args.r2_pct, args.max_steps, args.max_slots,
            include_trailing=include_trailing,
        )
        return 0 if k else 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
