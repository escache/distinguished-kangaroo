#!/usr/bin/env python3
"""
DEPRECATED — use export_ctheory_wrapped.py instead.

This script exports raw D1 kangaroo configs (~2^90 width → ~2^45 ops).
The correct phase-3 path is Wrapped CT (~2^25 ops) via export_ctheory_wrapped.py.

Legacy RCKangaroo export kept for reference only.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from kangaroo_solver.ctheory import (
    fused_r2,
    phase3_q_from_r1,
)
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.research import (
    build_research_jobs,
    c1_search_order,
    delta2_candidates,
    trailing_decomp,
)


def r1_feasible(r1: int, lo: int, hi: int) -> bool:
    r1c = r1**3
    return not (r1c + 2 * r1 * r1 + (r1 * r1 - 1) < lo or r1c > hi)


def build_candidates(
    n: int,
    r2_pct: float,
    *,
    include_trailing: bool,
    max_configs: int,
) -> list[dict]:
    target = get_puzzle(n)
    if not target or not target.public_key:
        raise SystemExit(f"puzzle #{n} missing pubkey")

    lo, hi = target.range_min, target.range_max
    pub = target.public_key
    c1_order = c1_search_order(n)

    slots: list[tuple[int, int, int, int, int]] = []
    seen: set[tuple[int, int, int]] = set()

    def add(prio: int, r2: int, c2: int, delta2: int, c1: int) -> None:
        key = (r2, c2, c1)
        if key in seen:
            return
        r1 = r2**3 + c2 * r2**2 + delta2
        if not r1_feasible(r1, lo, hi):
            return
        seen.add(key)
        slots.append((prio, r2, c2, delta2, c1))

    jobs = build_research_jobs(
        n, r2_pct,
        include_trailing=include_trailing,
        trailing_only=False,
    )
    for prio, r2, c2, hint, deep in jobs:
        for delta2 in delta2_candidates(r2, c2, lo, hi, hint=hint, deep=deep):
            for i, c1 in enumerate(c1_order):
                add(prio + i, r2, c2, delta2, c1)

    slots.sort(key=lambda x: x[0])
    out: list[dict] = []
    for prio, r2, c2, delta2, c1 in slots[:max_configs]:
        r1 = r2**3 + c2 * r2**2 + delta2
        base = r1**3 + c1 * r1 * r1
        d1_lo = max(0, lo - base)
        d1_hi = min(r1 * r1 - 1, hi - base)
        if d1_lo > d1_hi:
            continue
        q = phase3_q_from_r1(pub, r1, c1)
        out.append(
            {
                "priority": prio,
                "r2": r2,
                "c2": c2,
                "delta2": delta2,
                "r1": r1,
                "c1": c1,
                "d1_lo": d1_lo,
                "d1_hi": d1_hi,
                "q": q,
                "width_bits": (d1_hi - d1_lo + 1).bit_length(),
            }
        )
    return out


def write_configs(candidates: list[dict], out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for i, c in enumerate(candidates):
        name = f"puzzle135_ctheory_p3_{i:04d}_r{c['r2']}_c{c['c1']}.txt"
        path = out_dir / name
        path.write_text(f"{c['d1_lo']:x}\n{c['d1_hi']:x}\n{c['q']}\n")
        paths.append(path)
    return paths


def main() -> int:
    import warnings

    warnings.warn(
        "export_ctheory_phase3.py is deprecated — use export_ctheory_wrapped.py "
        "(raw D1 ~2^45 ops vs Wrapped CT ~2^25)",
        DeprecationWarning,
        stacklevel=1,
    )
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--puzzle", type=int, default=135)
    ap.add_argument("--r2-pct", type=float, default=0.03)
    ap.add_argument("--max-configs", type=int, default=50, help="Top-priority configs to export")
    ap.add_argument("--no-trailing", action="store_true")
    ap.add_argument("-o", "--output-dir", type=Path, default=Path("output/ctheory_phase3"))
    args = ap.parse_args()

    tr2, tc2, td2 = trailing_decomp()
    candidates = build_candidates(
        args.puzzle,
        args.r2_pct,
        include_trailing=not args.no_trailing,
        max_configs=args.max_configs,
    )
    paths = write_configs(candidates, args.output_dir)

    manifest = {
        "puzzle": args.puzzle,
        "count": len(candidates),
        "fused_r2": fused_r2(args.puzzle),
        "trailing": {"r2": tr2, "c2": tc2, "delta2": td2},
        "configs": candidates,
        "files": [str(p) for p in paths],
    }
    manifest_path = args.output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2))

    print(f"Exported {len(paths)} Phase-3 kangaroo configs → {args.output_dir}")
    print(f"Manifest: {manifest_path}")
    print("\nTop 5 (run on GPU in parallel):")
    for c in candidates[:5]:
        print(
            f"  prio={c['priority']} R2={c['r2']} C1={c['c1']} "
            f"D1 width≈2^{c['width_bits']} Q={c['q'][:20]}…"
        )
    print("\nRCKangaroo example:")
    c0 = candidates[0]
    print(
        f"  ./rckangaroo -gpu -range {c0['d1_lo']:#x} {c0['d1_hi']:#x} -pub {c0['q']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
