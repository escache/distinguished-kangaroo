#!/usr/bin/env python3
"""
Export GPU D1 kangaroo configs for puzzle #135 (honest ~2^44–47 ops/slot).

For N≥130 the correct per-slot phase-3 path is direct D1 kangaroo on [0, R1²),
not small-span Wrapped CT. Use with RCKangaroo on GPU.

  python3 export_ctheory_gpu_d1.py --tier minimal   # 1 slot, ~$44
  python3 export_ctheory_gpu_d1.py --tier focus     # 96 slots, ~$1k
  bash vultr/run_gpu_d1_batch.sh
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from kangaroo_solver.confidence import TIER_R2_HIT_RATES
from kangaroo_solver.ctheory import d1_kangaroo_budget, kangaroo_ops, phase3_q_from_r1
from kangaroo_solver.gpu_cost import estimate_batch
from kangaroo_solver.wrapped_export import (
    build_minimal_slots,
    build_wrapped_slots,
    manifest_summary,
    tier_r2_pct,
)


def _build_slots(tier: str, max_slots: int, max_delta2: int) -> list[dict]:
    if tier == "minimal":
        return build_minimal_slots(135)
    pct = tier_r2_pct(tier)  # type: ignore[arg-type]
    return build_wrapped_slots(
        135,
        pct,
        delta2_mode="strategic",
        max_delta2_per_job=max_delta2,
        max_slots=max_slots,
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tier", default=None, choices=("minimal", "focus", "quick", "normal", "wide"))
    ap.add_argument(
        "--goal",
        choices=("gpu_hunt", "blind_backtest", "budget_smoke"),
        default="gpu_hunt",
        help="Default tier when --tier omitted",
    )
    ap.add_argument("--max-slots", type=int, default=None, help="Cap slots (default: 1 minimal, 96 focus)")
    ap.add_argument("--max-delta2", type=int, default=16, help="Strategic Δ2 hints per (R2,C2)")
    ap.add_argument("--gpus", type=int, default=4)
    ap.add_argument("-o", type=Path, default=Path("output/ctheory_gpu_d1"))
    args = ap.parse_args()
    if args.tier is None:
        from kangaroo_solver.confidence import recommend_tier

        args.tier = recommend_tier(goal=args.goal)

    max_slots = args.max_slots
    if max_slots is None:
        max_slots = 1 if args.tier == "minimal" else 96

    slots = _build_slots(args.tier, max_slots, args.max_delta2)
    d1_slots = [s for s in slots if s.get("phase3_mode") == "d1"]

    args.o.mkdir(parents=True, exist_ok=True)
    configs: list[dict] = []

    for i, s in enumerate(d1_slots):
        d1_lo, d1_hi, steps = d1_kangaroo_budget(s["r1"], for_gpu=True)
        q = phase3_q_from_r1(s["pubkey"], s["r1"], s["c1"])
        name = f"p135_d1_{i:04d}_r{s['r2']}_c{s['c1']}.txt"
        path = args.o / name
        path.write_text(f"{d1_lo:x}\n{d1_hi:x}\n{q}\n")
        width = d1_hi - d1_lo + 1
        configs.append({
            **{k: s[k] for k in ("id", "priority", "r2", "c2", "delta2", "r1", "c1", "r2_label")},
            "d1_lo": d1_lo,
            "d1_hi": d1_hi,
            "q": q,
            "max_steps": steps,
            "ops_bits": round(math.log2(kangaroo_ops(math.log2(width))), 2),
            "width_bits": width.bit_length(),
            "file": str(path),
        })

    cost = estimate_batch([s["r1"] for s in d1_slots], num_gpus=args.gpus)

    manifest = {
        **manifest_summary(135, d1_slots),
        "tier": args.tier,
        "count": len(configs),
        "cost_estimate": cost,
        "configs": configs,
    }
    (args.o / "manifest.json").write_text(json.dumps(manifest, indent=2))

    print(f"Exported {len(configs)} GPU D1 configs → {args.o}")
    hit = TIER_R2_HIT_RATES.get(args.tier, TIER_R2_HIT_RATES.get("normal", 0))
    if args.tier == "focus":
        print(f"  tier={args.tier}  blind R2 hit on solved keys: ~{hit:.0%} (intentional #135 bet)")
    elif args.tier in TIER_R2_HIT_RATES:
        print(f"  tier={args.tier}  blind R2 hit on solved keys: ~{hit:.0%}")
    print(
        f"  ops≈2^{cost['ops_bits_per_slot']}  "
        f"wall≈{cost['wall_hours']}h  cost≈${cost['cost_usd']:.0f} "
        f"({args.gpus}× {cost['gpu']}, {cost.get('completion_factor', 2.5)}× completion)"
    )
    for c in configs[:5]:
        print(f"  id={c['id']} R2={c['r2']} C1={c['c1']} Δ2={c['delta2']} ops≈2^{c['ops_bits']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
