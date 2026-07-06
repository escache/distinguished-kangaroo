#!/usr/bin/env python3
"""
Export Wrapped CT hunt manifest for puzzle #135.

Correct phase-3 path: multi-target wrapped kangaroo (~2^25 ops/slot).
Legacy export_ctheory_phase3.py emits raw D1 intervals (~2^90) — wrong for GPU.

Vultr run:
  python3 export_ctheory_wrapped.py --tier focus
  bash vultr/run_wrapped_all.sh
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kangaroo_solver.wrapped_export import build_wrapped_slots, manifest_summary

TIERS = {
    "focus": 0.0,
    "quick": 0.01,
    "normal": 0.03,
    "wide": 0.05,
}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--puzzle", type=int, default=135)
    ap.add_argument("--tier", choices=TIERS, default="focus")
    ap.add_argument("--r2-pct", type=float, default=None)
    ap.add_argument("--window", type=int, default=7)
    ap.add_argument("--max-slots", type=int, default=None)
    ap.add_argument("--trailing-only", action="store_true")
    ap.add_argument("--no-trailing", action="store_true")
    ap.add_argument("-o", "--output-dir", type=Path, default=Path("output/ctheory_wrapped"))
    args = ap.parse_args()

    r2_pct = args.r2_pct if args.r2_pct is not None else TIERS[args.tier]
    single_delta2 = args.tier == "focus" or args.trailing_only
    slots = build_wrapped_slots(
        args.puzzle,
        r2_pct,
        include_trailing=not args.no_trailing,
        trailing_only=args.trailing_only,
        window=args.window,
        max_slots=args.max_slots,
        single_delta2=single_delta2,
    )
    manifest = manifest_summary(args.puzzle, slots)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = args.output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2))

    print(f"Exported {len(slots)} Wrapped CT slots → {args.output_dir}")
    print(f"Manifest: {manifest_path}")
    print(f"Algorithm: {slots[0].get('phase3_mode', 'wrapped')} (~2^{slots[0]['wrapped_ops_bits'] if slots else '?'} ops/slot)")
    print("\nTop 5 slots:")
    for s in slots[:5]:
        print(
            f"  id={s['id']} prio={s['priority']} R2={s['r2']} C2={s['c2']} C1={s['c1']} "
            f"wrapped≈2^{s['wrapped_ops_bits']} (D1 raw would be 2^{s['d1_raw_bits']})"
        )
    print("\nVultr:")
    print("  bash vultr/run_wrapped_all.sh")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
