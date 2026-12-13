#!/usr/bin/env python3
"""One-shot puzzle #140 C-Theory GPU hunt pipeline.

Calibrate from solved #135, compose the optimized hunt stack (shortcuts + PWSK),
seal GPU configs, and optionally launch the hunt.

Examples::

  python3 scripts/run_puzzle140.py
  python3 scripts/run_puzzle140.py narrow --gpus 24
  python3 scripts/run_puzzle140.py anchor --run --gpus 24
  python3 scripts/run_puzzle140.py narrow --pwsk-budget 10000000 --run
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kangaroo_solver.ctheory_stack import compose_hunt_stack  # noqa: E402

PUZZLE = 140
DEFAULT_OUT = ROOT / "output" / "ctheory_gpu_d1_p140"
DEFAULT_PWSK_NARROW = 10_000_000


def _tier_defaults(tier: str) -> dict:
    if tier == "anchor":
        return {
            "tier": "anchor",
            "d1_preset": "two_phase_high_n",
            "max_slots": 3,
            "pwsk_total_budget": 500_000,
        }
    if tier == "minimal":
        return {
            "tier": "minimal",
            "d1_preset": "high_n_minmax",
            "max_slots": 1,
            "pwsk_total_budget": None,
        }
    return {
        "tier": "narrow",
        "d1_preset": "two_phase_high_n",
        "max_slots": 96,
        "pwsk_total_budget": DEFAULT_PWSK_NARROW,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "tier",
        nargs="?",
        default="anchor",
        choices=("anchor", "narrow", "minimal"),
        help="Hunt wave (default: anchor — 3 calibrated R₂ slots)",
    )
    ap.add_argument("-o", type=Path, default=DEFAULT_OUT, help="GPU config output dir")
    ap.add_argument("--gpus", type=int, default=24, help="GPUs for hunt launcher hint")
    ap.add_argument("--pwsk-budget", type=int, default=None, help="Override PWSK hop budget")
    ap.add_argument(
        "--no-d1-histogram",
        action="store_true",
        help="PWSK: FUSED-distance prior only",
    )
    ap.add_argument(
        "--skip-calibrate",
        action="store_true",
        help="Skip setup_puzzle140.py (playbook + calibration JSON)",
    )
    ap.add_argument(
        "--run",
        action="store_true",
        help="Launch vultr/run_puzzle140_hunt.sh after export",
    )
    ap.add_argument("--json", action="store_true", help="Print hunt_stack.json")
    args = ap.parse_args()

    if not args.skip_calibrate:
        r = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "setup_puzzle140.py"), "--gpus", str(args.gpus)],
            cwd=ROOT,
        )
        if r.returncode != 0:
            return r.returncode

    defaults = _tier_defaults(args.tier)
    pwsk = args.pwsk_budget if args.pwsk_budget is not None else defaults["pwsk_total_budget"]

    stack = compose_hunt_stack(
        PUZZLE,
        tier=defaults["tier"],
        d1_preset=defaults["d1_preset"],
        max_slots=defaults["max_slots"],
        pwsk_total_budget=pwsk,
        use_d1_histogram=not args.no_d1_histogram,
    )
    manifest = stack.seal_manifest(args.o)
    jobs = stack.write_gpu_configs(args.o)

    acct = stack.as_dict().get("stack_accounting", {})
    print(f"Puzzle #140 hunt stack → {args.o}")
    print(f"  tier={args.tier}  slots={manifest.get('count')}  d1={defaults['d1_preset']}")
    if acct:
        print(
            f"  stack_ops≈2^{acct.get('ops_bits_sum_est')} "
            f"(mean 2^{acct.get('ops_bits_mean')}/slot)"
        )
    if manifest.get("pwsk", {}).get("enabled"):
        print(f"  pwsk_total={manifest['pwsk'].get('total_budget')}")
    for s in stack.shortcuts:
        print(f"  shortcut[{s.action}] {s.code}: {s.message}")
    if jobs:
        print(f"  bridge_jobs={len(jobs)}  sample: {jobs[0].command[:80]}…")

    if args.json:
        import json
        print(json.dumps(stack.as_dict(), indent=2))

    if args.run:
        env = {
            **dict(__import__("os").environ),
            "PUZZLE": str(PUZZLE),
            "NUM_GPUS": str(args.gpus),
            "CONFIG_DIR": str(args.o),
            "MANIFEST": str(args.o / "manifest.json"),
        }
        hunt = subprocess.run(
            ["bash", str(ROOT / "vultr/run_puzzle140_hunt.sh")],
            cwd=ROOT,
            env=env,
        )
        return hunt.returncode

    print()
    print("Next:")
    print(f"  PUZZLE=140 NUM_GPUS={args.gpus} bash vultr/run_puzzle140_hunt.sh")
    if args.tier == "anchor":
        print("  python3 scripts/run_puzzle140.py narrow   # widen on miss")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
