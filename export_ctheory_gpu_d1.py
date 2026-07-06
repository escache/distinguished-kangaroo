#!/usr/bin/env python3
"""
Export GPU D1 kangaroo configs for puzzle #135 (honest ~2^44–46 ops/slot).

For N≥130 the correct per-slot phase-3 path is direct D1 kangaroo on [0, R1²),
not small-span Wrapped CT. Use with RCKangaroo on GPU.

  python3 export_ctheory_gpu_d1.py --tier focus
  bash vultr/run_gpu_d1_batch.sh
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from kangaroo_solver.ctheory import d1_kangaroo_budget, kangaroo_ops, phase3_q_from_r1
from kangaroo_solver.wrapped_export import build_wrapped_slots, manifest_summary


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--tier", default="focus")
    ap.add_argument("--max-slots", type=int, default=96)
    ap.add_argument("--max-delta2", type=int, default=16, help="Strategic Δ2 hints per (R2,C2)")
    ap.add_argument("-o", type=Path, default=Path("output/ctheory_gpu_d1"))
    args = ap.parse_args()

    pct = {"focus": 0.0, "quick": 0.01, "normal": 0.03, "wide": 0.05}[args.tier]
    slots = build_wrapped_slots(
        135,
        pct,
        delta2_mode="strategic",
        max_delta2_per_job=args.max_delta2,
        max_slots=args.max_slots,
    )
    d1_slots = [s for s in slots if s.get("phase3_mode") == "d1"]

    args.o.mkdir(parents=True, exist_ok=True)
    paths: list[str] = []
    configs: list[dict] = []

    for i, s in enumerate(d1_slots):
        d1_lo, d1_hi, steps = d1_kangaroo_budget(s["r1"], for_gpu=True)
        q = phase3_q_from_r1(s["pubkey"], s["r1"], s["c1"])
        name = f"p135_d1_{i:04d}_r{s['r2']}_c{s['c1']}.txt"
        path = args.o / name
        path.write_text(f"{d1_lo:x}\n{d1_hi:x}\n{q}\n")
        paths.append(str(path))
        width = d1_hi - d1_lo + 1
        configs.append({
            **{k: s[k] for k in ("id", "priority", "r2", "c2", "delta2", "r1", "c1")},
            "d1_lo": d1_lo,
            "d1_hi": d1_hi,
            "q": q,
            "max_steps": steps,
            "ops_bits": round(math.log2(kangaroo_ops(math.log2(width))), 2),
            "width_bits": width.bit_length(),
            "file": str(path),
        })

    manifest = {
        "puzzle": 135,
        "algorithm": "d1_kangaroo",
        "tier": args.tier,
        "count": len(configs),
        "note": "Direct D1 on [0,R1²) — ~2^44–46 ops/slot. Run on GPU via RCKangaroo.",
        "configs": configs,
    }
    (args.o / "manifest.json").write_text(json.dumps(manifest, indent=2))

    print(f"Exported {len(configs)} GPU D1 configs → {args.o}")
    for c in configs[:5]:
        print(f"  id={c['id']} R2={c['r2']} C1={c['c1']} ops≈2^{c['ops_bits']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
