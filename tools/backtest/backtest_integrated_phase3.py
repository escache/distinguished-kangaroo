#!/usr/bin/env python3
"""
Integrated Phase-1 R2 + Phase-3 backtest (sophisticated decomposition).

Combines:
  - Phase 1: FUSED R2 prediction and ±pct search window (slot count)
  - Phase 2 oracle: true R1, C1 from decompose_full()
  - Phase 3: puzzle_bounded_d1 reduction, wrapped CT (W=7), phase3_mode

Default key set: VERIFIED hierarchy rows with N in [67, 120] (11 keys).
"""

from __future__ import annotations

import argparse
import json
import statistics
from dataclasses import asdict, dataclass
from pathlib import Path

from backtest_phase3_space import min_wrapped_window, wrapped_ewrap_covers
from kangaroo_solver.ctheory import (
    VERIFIED,
    decompose_full,
    fused_r2,
    phase3_mode,
    puzzle_bounded_d1,
    r2_search_window,
)
from kangaroo_solver.puzzle_db import load_puzzles


@dataclass
class IntegratedRow:
    n: int
    r1_bits: int
    d1_bits: int
    bounded_retained_pct: float
    phase3_mode: str
    wrapped_w7: bool
    r2_slots: int
    true_r2: int
    fused_r2: float
    best_r2: float
    true_r2_in_window: bool
    min_wrapped_window: int | None


def phase3_mode_label(r1: int, n: int, window: int = 7) -> str:
    """Human-readable phase-3 strategy label."""
    mode = phase3_mode(r1, n, window)
    return "wrapped_CT_possible" if mode == "wrapped" else "d1_kangaroo"


def analyze_verified_row(
    n: int,
    k: int,
    k_lo: int,
    k_hi: int,
    *,
    r2_pct: float,
    window: int,
) -> IntegratedRow:
    d = decompose_full(k)
    r1, c1, d1 = d.r1, d.c1, d.d1
    true_r2 = d.r2

    full_width = r1 * r1
    d1_lo, d1_hi = puzzle_bounded_d1(r1, c1, k_lo, k_hi)
    bounded_width = max(0, d1_hi - d1_lo + 1)
    retained = 100.0 * bounded_width / full_width if full_width else 100.0

    fused = fused_r2(n)
    _, r2_lo, r2_hi = r2_search_window(n, r2_pct)
    r2_slots = r2_hi - r2_lo + 1
    in_window = r2_lo <= true_r2 <= r2_hi

    # Best R2: true / FUSED (1.0 = perfect Phase-1 prediction).
    best_r2 = true_r2 / fused if fused else 0.0

    covers, _, _ = wrapped_ewrap_covers(k, r1, c1, window)
    min_w, _ = min_wrapped_window(k, r1, c1)

    return IntegratedRow(
        n=n,
        r1_bits=r1.bit_length(),
        d1_bits=d1.bit_length(),
        bounded_retained_pct=round(retained, 1),
        phase3_mode=phase3_mode_label(r1, n, window),
        wrapped_w7=covers,
        r2_slots=r2_slots,
        true_r2=true_r2,
        fused_r2=round(fused, 1),
        best_r2=round(best_r2, 6),
        true_r2_in_window=in_window,
        min_wrapped_window=min_w,
    )


def run_backtest(
    *,
    min_n: int = 67,
    max_n: int = 120,
    r2_pct: float = 0.04,
    window: int = 7,
) -> dict:
    puzzles = {p.number: p for p in load_puzzles() if p.private_key}
    verified_ns = [int(row["N"]) for row in VERIFIED if min_n <= int(row["N"]) <= max_n]

    rows: list[IntegratedRow] = []
    for n in verified_ns:
        p = puzzles.get(n)
        if not p:
            continue
        k = int(p.private_key, 16)  # type: ignore[arg-type]
        rows.append(
            analyze_verified_row(
                n,
                k,
                p.range_min,
                p.range_max,
                r2_pct=r2_pct,
                window=window,
            )
        )

    in_win = sum(1 for r in rows if r.true_r2_in_window)
    wrapped_hits = sum(1 for r in rows if r.wrapped_w7)
    wrapped_possible = sum(1 for r in rows if r.phase3_mode == "wrapped_CT_possible")

    return {
        "title": "Integrated Phase-1 R2 + Phase-3 Backtest (Sophisticated Decomposition)",
        "count": len(rows),
        "r2_tolerance_pct": r2_pct,
        "wrapped_window": window,
        "summary": {
            "true_r2_in_window": in_win,
            "true_r2_in_window_pct": round(100 * in_win / max(len(rows), 1), 1),
            "wrapped_covers_w7": wrapped_hits,
            "wrapped_ct_possible": wrapped_possible,
            "mean_best_r2": round(statistics.mean(r.best_r2 for r in rows), 4) if rows else 0,
            "mean_abs_best_r2_err": round(
                statistics.mean(abs(r.best_r2 - 1.0) for r in rows), 4
            )
            if rows
            else 0,
        },
        "rows": [asdict(r) for r in rows],
    }


def format_report(data: dict) -> str:
    pct = int(data["r2_tolerance_pct"] * 100)
    w = data["wrapped_window"]
    summary = data["summary"]
    lines = [
        f"# {data['title']}",
        "",
        f"**{data['count']}** solved keys analyzed.",
        f"R2 tolerance: **±{pct}%**",
        "",
        "## Summary",
        "",
        f"- True R2 in FUSED ±{pct}% window: **{summary['true_r2_in_window']}/{data['count']}** "
        f"({summary['true_r2_in_window_pct']}%)",
        f"- Phase-3 wrapped CT possible (mode): **{summary['wrapped_ct_possible']}/{data['count']}**",
        f"- Wrapped ewrap covers at W={w}: **{summary['wrapped_covers_w7']}/{data['count']}**",
        f"- Mean best R2 (true/FUSED): **{summary['mean_best_r2']:.4f}** "
        f"(|err| from 1.0: {summary['mean_abs_best_r2_err']:.4f})",
        "",
        f"## High-N puzzles (N ≥ 67) — with R2 slots",
        "",
        "| N | R1 (bits) | D1 bits | Bounded reduction | Phase3 Mode | "
        f"Wrapped W={w} | R2 slots | Best R2 |",
        "|---|-----------|---------|-------------------|-------------|"
        f"-------------|----------|-----------|",
    ]
    for r in data["rows"]:
        lines.append(
            f"| {r['n']} | {r['r1_bits']} | {r['d1_bits']} | "
            f"{r['bounded_retained_pct']:.1f}% | {r['phase3_mode']} | "
            f"{'✓' if r['wrapped_w7'] else '✗'} | {r['r2_slots']} | {r['best_r2']:.6f} |"
        )

    lines += [
        "",
        "## Column definitions",
        "",
        "- **R1 (bits) / D1 bits**: actual `decompose_full()` bit lengths (oracle R1, C1).",
        f"- **Bounded reduction**: % of full `[0, R1²)` retained after puzzle-range clip "
        "(100% = no narrowing for N≥67).",
        "- **Phase3 Mode**: `wrapped_CT_possible` when span-based cluster search applies; "
        "`d1_kangaroo` when direct D1 search is required.",
        f"- **Wrapped W={w}**: whether ∃ r ∈ [R1±W] with ewrap = k − base_wrap(r) in span.",
        f"- **R2 slots**: integer count in FUSED ±{pct}% window (`r2_search_window`).",
        "- **Best R2**: true R2 / FUSED R2 (1.0 = perfect Phase-1 prediction).",
        "",
        "## Interpretation",
        "",
        "1. **Phase-1** FUSED R2 lands within ±4% on most VERIFIED keys; use ±4–5% for hunt tiers.",
        "2. **puzzle_bounded_d1** retains 100% of D1 space for N≥67 — puzzle range is too wide.",
        "3. **Wrapped CT at W=7** rarely covers true ewrap for N≥67; min-W often exceeds 50k.",
        "4. **N≥80** switches to `d1_kangaroo` — direct D1 Pollard kangaroo is the honest phase-3 path.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--min-n", type=int, default=67)
    ap.add_argument("--max-n", type=int, default=120)
    ap.add_argument("--r2-pct", type=float, default=0.04)
    ap.add_argument("--window", type=int, default=7)
    ap.add_argument("-o", type=Path, default=Path("output/integrated_phase3_backtest.md"))
    args = ap.parse_args()

    data = run_backtest(
        min_n=args.min_n,
        max_n=args.max_n,
        r2_pct=args.r2_pct,
        window=args.window,
    )
    report = format_report(data)

    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(report)
    json_path = args.o.with_suffix(".json")
    json_path.write_text(json.dumps(data, indent=2))

    print(report)
    print(f"\nWrote {args.o} and {json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
