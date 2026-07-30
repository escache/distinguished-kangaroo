#!/usr/bin/env python3
"""
Export GPU D1 kangaroo configs for puzzle #135 (honest ~2^44–47 ops/slot).

For N≥130 the correct per-slot phase-3 path is direct D1 kangaroo on [0, R1²),
not small-span Wrapped CT. Use with RCKangaroo on GPU.

  python3 export_ctheory_gpu_d1.py --tier minimal   # 1 slot, FUSED-nearest R2
  python3 export_ctheory_gpu_d1.py --tier narrow    # two_phase: 1195 R₂, 96 slots
  python3 export_ctheory_gpu_d1.py --tier narrow --d1-preset high_n_minmax  # ~54% narrower D1
  python3 export_ctheory_gpu_d1.py --tier focus     # 96 slots
  bash vultr/run_gpu_d1_batch.sh
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from kangaroo_solver.bec import (
    build_bec_envelope,
    enrich_config,
    finalize_manifest,
    slots_searched_from_configs,
)
from kangaroo_solver.ctheory import d1_kangaroo_budget, kangaroo_ops, phase3_q_from_r1
from kangaroo_solver.d1_narrowing import (
    D1NarrowPreset,
    narrowed_d1_interval,
    two_phase_d1_intervals,
)
from kangaroo_solver.gpu_cost import estimate_batch
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.wrapped_export import (
    build_fused_ranked_slots,
    build_minimal_slots,
    build_narrow_slots,
    build_wrapped_slots,
    manifest_summary,
    tier_r2_pct,
)


def _build_slots(tier: str, max_slots: int, max_delta2: int) -> list[dict]:
    if tier == "minimal":
        return build_minimal_slots(135, fused_first=True)
    if tier == "narrow":
        return build_narrow_slots(135, preset="two_phase", max_slots=max_slots)
    if tier == "lattice":
        return build_fused_ranked_slots(
            135, max_slots=max_slots, max_delta2_per_job=max_delta2,
        )
    pct = tier_r2_pct(tier)  # type: ignore[arg-type]
    return build_wrapped_slots(
        135,
        pct,
        delta2_mode="strategic",
        max_delta2_per_job=max_delta2,
        max_slots=max_slots,
        include_trailing=False,
    )


def _d1_bounds_for_slot(
    s: dict,
    preset: D1NarrowPreset,
    phase: int,
    k_lo: int,
    k_hi: int,
) -> list[tuple[int, int, int]]:
    """Return list of (d1_lo, d1_hi, phase) for export."""
    r1, c1 = s["r1"], s["c1"]
    if preset == "full":
        return [(0, r1 * r1 - 1, 1)]
    if preset == "puzzle_bounded":
        iv = narrowed_d1_interval(r1, c1, k_lo, k_hi, preset)
        return [(iv.d1_lo, iv.d1_hi, 1)]
    if preset == "high_n_minmax":
        iv = narrowed_d1_interval(r1, c1, k_lo, k_hi, preset)
        return [(iv.d1_lo, iv.d1_hi, 1)]
    if preset == "two_phase_high_n":
        p1, low, high = two_phase_d1_intervals(r1, c1, k_lo, k_hi)
        if phase == 1:
            return [(p1.d1_lo, p1.d1_hi, 1)]
        out: list[tuple[int, int, int]] = []
        if low:
            out.append((low.d1_lo, low.d1_hi, 2))
        if high:
            out.append((high.d1_lo, high.d1_hi, 2))
        return out or [(p1.d1_lo, p1.d1_hi, 1)]
    return [(0, r1 * r1 - 1, 1)]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tier", default="focus", choices=("minimal", "narrow", "focus", "lattice", "quick", "normal", "wide"))
    ap.add_argument("--max-slots", type=int, default=None, help="Cap slots (default: 1 minimal, 96 focus/lattice)")
    ap.add_argument("--max-delta2", type=int, default=16, help="Strategic Δ2 hints per (R2,C2)")
    ap.add_argument("--d1-preset", default="full", choices=(
        "full", "puzzle_bounded", "high_n_minmax", "two_phase_high_n",
    ))
    ap.add_argument("--d1-phase", type=int, default=1, choices=(1, 2),
                    help="For two_phase_high_n: export phase 1 band or phase 2 tails")
    ap.add_argument("--gpus", type=int, default=4)
    ap.add_argument("-o", type=Path, default=Path("output/ctheory_gpu_d1"))
    args = ap.parse_args()

    max_slots = args.max_slots
    if max_slots is None:
        max_slots = 1 if args.tier == "minimal" else 96

    slots = _build_slots(args.tier, max_slots, args.max_delta2)
    d1_slots = [s for s in slots if s.get("phase3_mode") == "d1"]
    target = get_puzzle(135)
    k_lo, k_hi = target.range_min, target.range_max

    args.o.mkdir(parents=True, exist_ok=True)
    configs: list[dict] = []
    cfg_idx = 0

    for s in d1_slots:
        bounds_list = _d1_bounds_for_slot(
            s, args.d1_preset, args.d1_phase, k_lo, k_hi,
        )
        for d1_lo, d1_hi, d1_phase in bounds_list:
            d1_lo, d1_hi, steps = d1_kangaroo_budget(
                s["r1"], for_gpu=True, d1_lo=d1_lo, d1_hi=d1_hi,
            )
            q = phase3_q_from_r1(s["pubkey"], s["r1"], s["c1"])
            phase_tag = f"_p{d1_phase}" if args.d1_preset == "two_phase_high_n" else ""
            name = (
                f"p135_d1_{cfg_idx:04d}_r{s['r2']}_c{s['c1']}{phase_tag}.txt"
            )
            path = args.o / name
            path.write_text(f"{d1_lo:x}\n{d1_hi:x}\n{q}\n")
            width = d1_hi - d1_lo + 1
            cfg = {
                **{k: s[k] for k in ("id", "priority", "r2", "c2", "delta2", "r1", "c1", "r2_label")},
                "d1_preset": args.d1_preset,
                "d1_phase": d1_phase,
                "d1_lo": d1_lo,
                "d1_hi": d1_hi,
                "q": q,
                "max_steps": steps,
                "ops_bits": round(math.log2(kangaroo_ops(math.log2(width))), 2),
                "width_bits": width.bit_length(),
                "file": str(path),
            }
            configs.append(enrich_config(cfg, s, 135))
            cfg_idx += 1

    cost = estimate_batch([c["r1"] for c in configs], num_gpus=args.gpus)
    if configs:
        cost = {
            **cost,
            "ops_bits_per_slot": round(
                sum(c["ops_bits"] for c in configs) / len(configs), 2,
            ),
        }

    manifest = finalize_manifest({
        **manifest_summary(135, d1_slots),
        "tier": args.tier,
        "d1_preset": args.d1_preset,
        "d1_phase": args.d1_phase if args.d1_preset == "two_phase_high_n" else None,
        "count": len(configs),
        "cost_estimate": cost,
        "configs": configs,
        "bec": {
            **build_bec_envelope(
                n=135,
                tier=args.tier,
                d1_preset=args.d1_preset,
                d1_phase=args.d1_phase if args.d1_preset == "two_phase_high_n" else None,
                pubkey=target.public_key,
                address=target.address,
                k_lo=k_lo,
                k_hi=k_hi,
            ),
            "slots_searched": slots_searched_from_configs(configs),
        },
    })
    (args.o / "manifest.json").write_text(json.dumps(manifest, indent=2))

    print(f"Exported {len(configs)} GPU D1 configs → {args.o}")
    cost_text = (
        f"${cost['cost_usd']:.0f}" if cost["cost_usd"] is not None
        else "n/a (no matching provider price)"
    )
    print(
        f"  tier={args.tier}  d1_preset={args.d1_preset}  ops≈2^{cost['ops_bits_per_slot']}  "
        f"wall≈{cost['wall_hours']}h  cost≈{cost_text} ({args.gpus}× {cost['gpu']})"
    )
    for c in configs[:5]:
        print(f"  id={c['id']} R2={c['r2']} C1={c['c1']} Δ2={c['delta2']} ops≈2^{c['ops_bits']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
