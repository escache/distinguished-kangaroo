#!/usr/bin/env python3
"""Allocate PWSK Phase-3 budgets onto an existing C-Theory GPU manifest.

Does not change slot geometry — only ``pwsk_budget`` / ``pwsk_weight`` fields.

  python3 scripts/allocate_pwsk_slot_budgets.py output/ctheory_gpu_d1/manifest.json
  python3 scripts/allocate_pwsk_slot_budgets.py manifest.json -o manifest_pwsk.json --budget 1000000
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kangaroo_solver.pwsk_budget import write_budget_manifest


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("manifest", type=Path, help="Input GPU D1 manifest.json")
    ap.add_argument("-o", type=Path, default=None, help="Output path (default: *_pwsk.json)")
    ap.add_argument("--budget", type=int, default=None, help="Total hop budget across slots")
    ap.add_argument(
        "--no-d1-histogram",
        action="store_true",
        help="Use FUSED-distance prior only (ignore D1 histogram)",
    )
    args = ap.parse_args()

    if not args.manifest.is_file():
        print(f"manifest not found: {args.manifest}", file=sys.stderr)
        return 1

    annotated = write_budget_manifest(
        args.manifest,
        args.o,
        total_budget=args.budget,
        use_d1_histogram=not args.no_d1_histogram,
    )
    out = args.o or args.manifest.with_name(args.manifest.stem + "_pwsk.json")
    pwsk = annotated.get("pwsk", {})
    print(f"Wrote PWSK budget manifest → {out}")
    print(
        f"  slots={len(annotated.get('configs') or [])}  "
        f"total_budget={pwsk.get('total_budget')}  "
        f"fused_H={pwsk.get('fused_prior_entropy_bits')} bits  "
        f"speedup≈{pwsk.get('theoretical_speedup_vs_flat_fused')}"
    )
    # Show top-3 weighted slots
    ranked = sorted(
        annotated.get("configs") or [],
        key=lambda c: c.get("pwsk_weight", 0),
        reverse=True,
    )
    for c in ranked[:3]:
        print(
            f"  r2={c.get('r2')} weight={c.get('pwsk_weight')} "
            f"budget={c.get('pwsk_budget')} d1=[{c.get('d1_lo')},{c.get('d1_hi')}]"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
