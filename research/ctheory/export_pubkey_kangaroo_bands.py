#!/usr/bin/env python3
"""Export C-Theory-ordered kangaroo jobs for a pubkey-known puzzle.

  PYTHONPATH=. python3 research/ctheory/export_pubkey_kangaroo_bands.py --puzzle 140
  PYTHONPATH=. python3 research/ctheory/export_pubkey_kangaroo_bands.py --puzzle 135 --holdout
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from kangaroo_solver.pubkey_kangaroo_plan import (
    DEFAULT_PCT,
    export_plan,
    holdout_contains_key,
    plan_pubkey_kangaroo,
)
from kangaroo_solver.puzzle_db import get_puzzle


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--puzzle", type=int, default=140)
    ap.add_argument("--pct", type=float, default=DEFAULT_PCT)
    ap.add_argument("-o", "--output", type=Path, default=None)
    ap.add_argument("--holdout", action="store_true", help="require a known key and report probe coverage")
    args = ap.parse_args()
    target = get_puzzle(args.puzzle)
    if not target or not target.public_key:
        print(f"puzzle #{args.puzzle} is not kangaroo-eligible", file=sys.stderr)
        return 1
    plan = plan_pubkey_kangaroo(target, args.pct)
    out = args.output or (_ROOT / "output" / f"pubkey_kangaroo_{args.puzzle}")
    paths = export_plan(plan, out)
    print(f"# pubkey kangaroo plan — puzzle {args.puzzle}")
    print(f"pubkey {plan['public_key']}")
    print(f"fused R2 {plan['fused_r2']:.3f}  legal {plan['legal_r2'][0]}–{plan['legal_r2'][1]}")
    print(f"full kangaroo 2^{plan['full_ops_bits']:.2f}  probe mass {plan['probe_mass']:.4f}")
    print(f"exhaust vs full {plan['exhaust_ops_vs_full']:.3f}  expected vs full {plan['expected_ops_vs_full']}")
    loo = plan["loo"]
    print(f"N>={loo['floor']} fused ±{args.pct:.3%} coverage {loo['hits']}/{loo['tested']}")
    for job in plan["jobs"]:
        print(
            f"  {job['name']:16} 2^{math.log2(job['ops']):.2f} ops  "
            f"{job['ops_vs_full']:.3f}×full  [{job['k_lo']:x} .. {job['k_hi']:x}]"
        )
    for note in plan["notes"]:
        print(f"- {note}")
    print("files:")
    for path in paths:
        print(f"  {path}")
    print(f"  {out / 'plan.json'}")
    if args.holdout:
        h = holdout_contains_key(args.puzzle, args.pct)
        print(json.dumps(h, indent=2))
        if not h["key_in_probe"]:
            return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
