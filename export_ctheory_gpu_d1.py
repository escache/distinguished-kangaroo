#!/usr/bin/env python3
"""
Export GPU D1 kangaroo configs for puzzle #135.

Phase 3 D1 search can be windowed around predicted centers (linreg/gap5 D1/R1²)
to cut ~2^46 ops/slot down to ~2^43 with --d1-pct 0.05 (default on focus/minimal).

  python3 export_ctheory_gpu_d1.py --tier minimal --no-trailing   # ~$11 windowed
  python3 export_ctheory_gpu_d1.py --tier focus --no-trailing
  python3 export_ctheory_gpu_d1.py --d1-full                      # legacy full R1²
  bash vultr/run_gpu_d1_batch.sh
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from kangaroo_solver.ctheory import d1_kangaroo_budget_for_slot, kangaroo_ops, phase3_q_from_r1
from kangaroo_solver.gpu_cost import estimate_batch
from kangaroo_solver.research import strategic_d1_centers
from kangaroo_solver.wrapped_export import (
    build_focus_slots,
    build_minimal_slots,
    build_wrapped_slots,
    manifest_summary,
    tier_r2_pct,
)


def _build_slots(
    tier: str,
    max_slots: int,
    max_delta2: int,
    *,
    include_trailing: bool = True,
) -> list[dict]:
    if tier == "minimal":
        return build_minimal_slots(135, include_trailing=include_trailing)
    if tier == "focus":
        return build_focus_slots(
            135,
            max_slots=max_slots,
            max_delta2_per_job=max_delta2,
            include_trailing=include_trailing,
        )
    pct = tier_r2_pct(tier)  # type: ignore[arg-type]
    return build_wrapped_slots(
        135,
        pct,
        delta2_mode="strategic",
        max_delta2_per_job=max_delta2,
        max_slots=max_slots,
        include_trailing=include_trailing,
    )


def _d1_exports_for_slot(
    s: dict,
    *,
    d1_pct: float,
    d1_multi: bool,
) -> list[tuple[int, int, int, str]]:
    """Return list of (d1_lo, d1_hi, steps, d1_label) per slot."""
    n = s.get("puzzle", 135)
    if d1_pct <= 0:
        lo, hi, steps = d1_kangaroo_budget_for_slot(
            s["r1"], s["c1"], s["range_min"], s["range_max"], n=n, for_gpu=True,
        )
        return [(lo, hi, steps, "d1_full")]

    out: list[tuple[int, int, int, str]] = []
    centers = strategic_d1_centers(s["r1"], n)
    if not d1_multi:
        centers = centers[:1]
    for center, label in centers:
        lo, hi, steps = d1_kangaroo_budget_for_slot(
            s["r1"], s["c1"], s["range_min"], s["range_max"],
            n=n, d1_pct=d1_pct, d1_center=center, for_gpu=True,
        )
        out.append((lo, hi, steps, label))
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tier", default="focus", choices=("minimal", "focus", "quick", "normal", "wide"))
    ap.add_argument("--max-slots", type=int, default=None, help="Cap slots (default: 1 minimal, 96 focus)")
    ap.add_argument("--max-delta2", type=int, default=16, help="Strategic Δ2 hints per (R2,C2)")
    ap.add_argument("--gpus", type=int, default=4)
    ap.add_argument("--no-trailing", action="store_true", help="Exclude TRAILING_138 from all slots")
    ap.add_argument(
        "--d1-pct",
        type=float,
        default=None,
        help="Phase-3 D1 window ±pct·R1² around predicted center (default: 0.05 focus/minimal, 0 wide)",
    )
    ap.add_argument("--d1-full", action="store_true", help="Full [0,R1²) D1 search (legacy ~2^46/slot)")
    ap.add_argument("--d1-multi", action="store_true", help="Export linreg + gap5 D1 windows per slot")
    ap.add_argument("-o", type=Path, default=Path("output/ctheory_gpu_d1"))
    args = ap.parse_args()

    max_slots = args.max_slots
    if max_slots is None:
        max_slots = 1 if args.tier == "minimal" else 128

    if args.d1_full:
        d1_pct = 0.0
    elif args.d1_pct is not None:
        d1_pct = args.d1_pct
    elif args.tier in ("minimal", "focus"):
        d1_pct = 0.05
    else:
        d1_pct = 0.0

    slots = _build_slots(
        args.tier, max_slots, args.max_delta2, include_trailing=not args.no_trailing,
    )
    d1_slots = [s for s in slots if s.get("phase3_mode") == "d1"]

    args.o.mkdir(parents=True, exist_ok=True)
    configs: list[dict] = []
    cfg_id = 0

    for s in d1_slots:
        q = phase3_q_from_r1(s["pubkey"], s["r1"], s["c1"])
        for d1_lo, d1_hi, steps, d1_label in _d1_exports_for_slot(
            s, d1_pct=d1_pct, d1_multi=args.d1_multi,
        ):
            name = f"p135_d1_{cfg_id:04d}_r{s['r2']}_c{s['c1']}.txt"
            path = args.o / name
            path.write_text(f"{d1_lo:x}\n{d1_hi:x}\n{q}\n")
            width = d1_hi - d1_lo + 1
            configs.append({
                **{k: s[k] for k in ("priority", "r2", "c2", "delta2", "r1", "c1", "r2_label")},
                "id": cfg_id,
                "d1_lo": d1_lo,
                "d1_hi": d1_hi,
                "d1_label": d1_label,
                "d1_pct": d1_pct,
                "q": q,
                "max_steps": steps,
                "ops_bits": round(math.log2(kangaroo_ops(math.log2(width))), 2),
                "width_bits": width.bit_length(),
                "file": str(path),
            })
            cfg_id += 1

    cost = estimate_batch(
        [c["r1"] for c in configs],
        num_gpus=args.gpus,
        ops_per_slot_list=[c["max_steps"] for c in configs],
    )

    manifest = {
        **manifest_summary(135, d1_slots),
        "tier": args.tier,
        "include_trailing": not args.no_trailing,
        "d1_pct": d1_pct,
        "d1_multi": args.d1_multi,
        "count": len(configs),
        "cost_estimate": cost,
        "configs": configs,
    }
    (args.o / "manifest.json").write_text(json.dumps(manifest, indent=2))

    print(f"Exported {len(configs)} GPU D1 configs → {args.o}")
    print(
        f"  tier={args.tier}  d1_pct={d1_pct}  ops≈2^{cost['ops_bits_per_slot']}  "
        f"wall≈{cost['wall_hours']}h  cost≈${cost['cost_usd']:.0f} ({args.gpus}× {cost['gpu']})"
    )
    for c in configs[:5]:
        print(
            f"  id={c['id']} R2={c['r2']} Δ2={c['delta2']} "
            f"D1={c['d1_label']} width={c['width_bits']}b ops≈2^{c['ops_bits']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
