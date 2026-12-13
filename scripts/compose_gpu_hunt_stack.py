#!/usr/bin/env python3
"""Compose modular C-Theory stack → sealed GPU D1 configs (PSC/RC).

Production path is GPU kangaroo. Example::

  python3 scripts/compose_gpu_hunt_stack.py --tier narrow --d1-preset two_phase_high_n
  python3 scripts/compose_gpu_hunt_stack.py --tier narrow --pwsk-budget 1000000
  python3 scripts/compose_gpu_hunt_stack.py --tier minimal -o output/ctheory_gpu_d1
  RUN_GPU=1 bash vultr/run_gpu_d1_batch.sh
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kangaroo_solver.ctheory_stack import compose_hunt_stack
from kangaroo_solver.executors import prefer_gpu_solver


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--puzzle", type=int, default=140)
    ap.add_argument(
        "--tier",
        default="anchor",
        choices=("minimal", "anchor", "narrow", "focus", "lattice", "quick", "normal", "wide"),
    )
    ap.add_argument(
        "--r2-preset",
        default="two_phase",
        help="R₂ narrowing preset (narrow tier)",
    )
    ap.add_argument(
        "--d1-preset",
        default="two_phase_high_n",
        choices=("full", "high_n_minmax", "two_phase_high_n"),
    )
    ap.add_argument("--d1-phase", type=int, default=1, choices=(1, 2))
    ap.add_argument("--max-slots", type=int, default=None)
    ap.add_argument(
        "--pwsk-budget",
        type=int,
        default=None,
        help="Total hop budget to allocate across slots in one pass",
    )
    ap.add_argument(
        "--no-d1-histogram",
        action="store_true",
        help="PWSK: FUSED-distance prior only",
    )
    ap.add_argument("-o", type=Path, default=None, help="Output dir (default: output/ctheory_gpu_d1_p{N})")
    ap.add_argument("--json", action="store_true", help="Print hunt_stack.json to stdout")
    args = ap.parse_args()

    outdir = args.o or Path(f"output/ctheory_gpu_d1_p{args.puzzle}")

    stack = compose_hunt_stack(
        args.puzzle,
        tier=args.tier,
        r2_preset=args.r2_preset,
        d1_preset=args.d1_preset,
        d1_phase=args.d1_phase,
        max_slots=args.max_slots,
        pwsk_total_budget=args.pwsk_budget,
        use_d1_histogram=not args.no_d1_histogram,
    )
    manifest = stack.seal_manifest(outdir)
    jobs = stack.write_gpu_configs(outdir)

    acct = stack.as_dict().get("stack_accounting", {})
    print(f"GPU hunt stack → {outdir}")
    print(f"  puzzle=#{args.puzzle}  tier={args.tier}  d1={args.d1_preset}")
    print(f"  slots={manifest.get('count')}  bridge_solver={prefer_gpu_solver()}")
    if acct:
        print(
            f"  stack_ops≈2^{acct.get('ops_bits_sum_est')} "
            f"(mean 2^{acct.get('ops_bits_mean')}/slot)"
        )
    print(f"  slot_contract={manifest.get('slot_contract', {}).get('version')}")
    print(f"  bec={((manifest.get('bec') or {}).get('manifest_sha256') or '')[:16]}…")
    print(f"  executor={manifest.get('executor')}  bridge_jobs={len(jobs)}")
    if manifest.get("pwsk", {}).get("enabled"):
        print(f"  pwsk_total={manifest['pwsk'].get('total_budget')}")
    for s in stack.shortcuts:
        print(f"  shortcut[{s.action}] {s.code}: {s.message}")
    if jobs:
        print(f"  sample_bridge_cmd: {jobs[0].command}")
    if args.json:
        print(json.dumps(stack.as_dict(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
