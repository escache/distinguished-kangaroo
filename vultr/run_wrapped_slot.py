#!/usr/bin/env python3
"""Run one Wrapped CT slot from manifest (correct ~2^25 phase-3 path)."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from kangaroo_solver.fast_ec import backend_name
from kangaroo_solver.kangaroo import warmup_kangaroo
from kangaroo_solver.wrapped_kangaroo import wrapped_ct_kangaroo


def write_solution(slot: dict, k: int, ewrap: int, elapsed: float, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        f"puzzle=135\n"
        f"private_key={k:064x}\n"
        f"address={slot['address']}\n"
        f"method=wrapped_ct\n"
        f"slot_id={slot['id']}\n"
        f"r2={slot['r2']}\nc2={slot['c2']}\ndelta2={slot['delta2']}\n"
        f"r1={slot['r1']}\nc1={slot['c1']}\n"
        f"ewrap={ewrap}\n"
        f"elapsed_s={elapsed:.1f}\n"
        f"ec_backend={backend_name()}\n"
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path, default=Path("output/ctheory_wrapped/manifest.json"))
    ap.add_argument("--slot-id", type=int, required=True)
    ap.add_argument("--max-steps", type=int, default=None, help="Override manifest max_steps")
    ap.add_argument("--solved", type=Path, default=Path("output/SOLVED.txt"))
    args = ap.parse_args()

    warmup_kangaroo()
    data = json.loads(args.manifest.read_text())
    slots = data["slots"]
    slot = next((s for s in slots if s["id"] == args.slot_id), None)
    if slot is None:
        print(f"slot {args.slot_id} not in manifest", file=sys.stderr)
        return 1

    mode = slot.get("phase3_mode", "wrapped")
    steps = args.max_steps if args.max_steps is not None else slot["max_steps"]
    t0 = time.time()
    print(
        f"slot {slot['id']}: R2={slot['r2']} C2={slot['c2']} C1={slot['c1']} "
        f"mode={mode} ops≈2^{slot['wrapped_ops_bits']} steps={steps:,} backend={backend_name()}",
        flush=True,
    )

    if mode == "d1":
        from kangaroo_solver.wrapped_kangaroo import d1_kangaroo
        k = d1_kangaroo(
            slot["pubkey"], slot["r1"], slot["c1"], 0, slot["r1"] * slot["r1"] - 1,
            max_wild_steps=steps, seed=slot["seed"],
        )
        if k is not None:
            print(f"SOLVED k={k:#x} in {time.time()-t0:.1f}s", flush=True)
            write_solution(slot, k, slot["c1"], 0, time.time() - t0, args.solved)
            return 0
        print(f"miss in {time.time()-t0:.1f}s", flush=True)
        return 2

    hit = wrapped_ct_kangaroo(
        slot["pubkey"],
        slot["r1"],
        slot["c1"],
        window=slot["window"],
        span=slot["span"],
        max_wild_steps=steps,
        seed=slot["seed"],
        range_min=slot["range_min"],
        range_max=slot["range_max"],
    )
    elapsed = time.time() - t0

    if hit:
        print(f"SOLVED k={hit.private_key:#x} in {elapsed:.1f}s", flush=True)
        write_solution(slot, hit.private_key, hit.ewrap, elapsed, args.solved)
        return 0

    print(f"miss in {elapsed:.1f}s", flush=True)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
