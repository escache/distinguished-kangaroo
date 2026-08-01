#!/usr/bin/env python3
"""
Double-check C-Theory confidence for puzzle #135.

Runs:
  1. Kangaroo √-law: width 2^W → ops ~2^(W/2)
  2. Tier coverage: would focus/quick/normal catch true R2,C2 on solved keys?
  3. Δ2 estimate accuracy on solved keys
  4. Step budget vs required ops (flags under-budget configs)
  5. #135 slot manifest audit
  6. Optional: live D1 kangaroo on a solved pubkey puzzle (proof of pipeline)
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

from kangaroo_solver.ctheory import (
    TRAILING_138,
    CPU_D1_STEP_CAP,
    decompose_level1,
    decompose_level2,
    decompose_level3,
    d1_kangaroo_budget,
    d1_kangaroo_required_ops,
    estimate_delta2,
    fused_r2,
    kangaroo_ops,
    phase3_mode,
    r2_linreg,
    r2_pn_weighted,
    r2_search_window,
    s3_deterministic,
)
from kangaroo_solver.gpu_cost import GPU_PROFILES, GPU_PROFILE_SOURCE, GPU_THROUGHPUT_PROFILES
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles
from kangaroo_solver.research import (
    build_research_jobs,
    research_r2_anchors,
    trailing_decomp,
)
from kangaroo_solver.wrapped_export import build_wrapped_slots
from kangaroo_solver.wrapped_kangaroo import d1_kangaroo

REPORT = Path("output/ctheory_confidence_report.md")


def check_sqrt_law() -> list[str]:
    lines = ["## 1. Kangaroo √-law (D1 width → ops)", ""]
    lines.append("| Puzzle | D1 width bits | ops bits | W/2 | ops−W/2 |")
    lines.append("|--------|---------------|----------|-----|---------|")
    for p in load_puzzles():
        if not p.private_key or not p.public_key or p.number < 65:
            continue
        k = int(p.private_key, 16)
        r1, _, _ = decompose_level1(k)
        w_bits = (r1 * r1).bit_length()
        ops = kangaroo_ops(w_bits)
        ops_bits = math.log2(ops)
        half = w_bits / 2
        lines.append(
            f"| #{p.number} | {w_bits} | {ops_bits:.2f} | {half:.1f} | {ops_bits - half:+.2f} |"
        )
    lines.append("")
    lines.append(
        "Expected: ops_bits ≈ W/2 + log₂(2.08) ≈ W/2 + 1.06. "
        "Ratio 2^W / 2^ops_bits ≈ 2^(W/2) ✓"
    )
    lines.append("")
    return lines


def tier_covers_r2(r2_true: int, n: int, pct: float, anchors_only: bool = False) -> bool:
    """True if true R2 falls in tier window (not anchor-point equality for pct>0)."""
    if anchors_only:
        anchors = research_r2_anchors(n, pct, anchors_only=True)
        return r2_true in {r for _, r, _ in anchors}
    _, lo, hi = r2_search_window(n, pct)
    return lo <= r2_true <= hi


def check_tier_coverage() -> list[str]:
    lines = ["## 2. Tier coverage on solved keys (true R2 in window?)", ""]
    tiers = [
        ("focus anchors", 0.0, True),
        ("quick ±1%", 0.01, False),
        ("normal ±3%", 0.03, False),
        ("wide ±5%", 0.05, False),
    ]
    lines.append("| N | R2 true | FUSED pred | error% | " + " | ".join(t[0] for t in tiers) + " |")
    lines.append("|---|---------|------------|--------|" + "|".join(["---"] * len(tiers)) + "|")

    hit_counts = {t[0]: 0 for t in tiers}
    total = 0
    for p in load_puzzles():
        if not p.private_key or p.number < 40:
            continue
        k = int(p.private_key, 16)
        r1, _, _ = decompose_level1(k)
        r2, _, _ = decompose_level2(r1)
        pred = fused_r2(p.number)
        err = (r2 - pred) / pred * 100 if pred else 0
        cols = []
        for name, pct, ao in tiers:
            ok = tier_covers_r2(r2, p.number, pct, anchors_only=ao)
            cols.append("✓" if ok else "✗")
            if ok:
                hit_counts[name] += 1
        total += 1
        lines.append(
            f"| {p.number} | {r2:,} | {pred:.0f} | {err:+.1f}% | " + " | ".join(cols) + " |"
        )

    lines.append("")
    lines.append("**Hit rates (per-puzzle tier at same N):**")
    for name, c in hit_counts.items():
        lines.append(f"- {name}: **{c}/{total}** ({100*c/total:.1f}%)")
    lines.append("")
    return lines


def check_delta2_estimates() -> list[str]:
    lines = ["## 3. Δ2 estimate accuracy (cube-root heuristic)", ""]
    exact = 0
    within_1k = 0
    total = 0
    rows = []
    for p in load_puzzles():
        if not p.private_key or p.number < 40:
            continue
        k = int(p.private_key, 16)
        r1, _, _ = decompose_level1(k)
        r2, c2, d2_true = decompose_level2(r1)
        est = estimate_delta2(r2, c2, p.range_min, p.range_max)
        diff = abs(est - d2_true)
        total += 1
        if est == d2_true:
            exact += 1
        if diff <= 1000:
            within_1k += 1
        if p.number >= 100:
            rows.append(f"| #{p.number} | {d2_true:,} | {est:,} | {diff:,} |")
    lines.append(f"- Exact match: **{exact}/{total}** ({100*exact/total:.1f}%)")
    lines.append(f"- Within ±1000: **{within_1k}/{total}** ({100*within_1k/total:.1f}%)")
    lines.append("")
    lines.append("| N | Δ2 true | Δ2 est | |diff| |")
    lines.append("|---|---------|--------|--------|")
    lines.extend(rows[:12])
    lines.append("")
    return lines


def check_step_budgets() -> list[str]:
    lines = ["## 4. Step budget vs required ops (#135 TRAILING slot)", ""]
    tr2, tc2, td2 = trailing_decomp()
    r1 = tr2**3 + tc2 * tr2**2 + td2
    dlo, dhi, cpu_steps = d1_kangaroo_budget(r1, for_gpu=False)
    _, _, gpu_steps = d1_kangaroo_budget(r1, for_gpu=True)
    width = r1 * r1
    needed = d1_kangaroo_required_ops(r1)
    pct_cpu = cpu_steps / needed * 100
    lines.append("| Metric | Value |")
    lines.append("|--------|-------|")
    lines.append(f"| R1 | {r1:,} |")
    lines.append(f"| D1 width | 2^{width.bit_length()} |")
    lines.append(f"| Required ops | 2^{math.log2(needed):.2f} ({needed:.2e}) |")
    lines.append(f"| CPU cap | 2^{math.log2(cpu_steps):.2f} ({cpu_steps:,}) |")
    lines.append(f"| CPU coverage | **{pct_cpu:.4f}%** |")
    lines.append(f"| GPU budget (no cap) | 2^{math.log2(gpu_steps):.2f} ({gpu_steps:.2e}) |")
    lines.append("")
    lines.append(
        f"CPU smoke cap = {CPU_D1_STEP_CAP:,} steps. "
        "GPU export uses `for_gpu=True` (required_ops, no cap)."
    )
    lines.append("")
    return lines


def check_gpu_cost() -> list[str]:
    """Rough cost/time for focus-tier GPU sweep using typical cloud rates."""
    lines = ["## 6. GPU cost estimate (focus tier, 48 slots)", ""]
    slots = build_wrapped_slots(135, 0.0, delta2_mode="strategic", max_slots=96)
    d1_slots = [s for s in slots if s.get("phase3_mode") == "d1"]
    if not d1_slots:
        lines.append("No D1 slots.")
        return lines

    ops_per_slot = d1_kangaroo_required_ops(d1_slots[0]["r1"])
    lines.append(f"- Slots: **{len(d1_slots)}** D1 kangaroo")
    lines.append(f"- Ops/slot: **~2^{math.log2(ops_per_slot):.2f}**")
    lines.append("")
    lines.append("| GPU | $/hr | est Gops/s | hr/slot | 4-GPU wall (12 slots each) | est cost |")
    lines.append("|-----|------|------------|---------|----------------------------|----------|")
    for name, rate, gops, _cap in GPU_PROFILES:
        hr_slot = ops_per_slot / gops / 3600
        wall = hr_slot * math.ceil(len(d1_slots) / 4)
        est_cost = wall * 4 * rate
        lines.append(
            f"| {name} | ${rate:.2f} | {gops/1e9:.1f} | {hr_slot:.1f} | {wall:.1f} | ${est_cost:.0f} |"
        )
    lines.append("")
    lines.append(
        f"Published throughput source: {GPU_PROFILE_SOURCE}. "
        "Assumes ~√-law completion at 2.5× expected ops. "
        "Parallel 4-GPU batch: each GPU runs 12 slots sequentially. "
        "Rates are `gpu_cost.GPU_PROFILES`; run `vultr/benchmark_gpu.sh` to measure."
    )
    lines.append("")
    return lines


def check_puzzle135() -> list[str]:
    lines = ["## 5. Puzzle #135 audit", ""]
    tr2, tc2, td2 = trailing_decomp()
    fused = fused_r2(135)
    _, qlo, qhi = r2_search_window(135, 0.01)
    _, nlo, nhi = r2_search_window(135, 0.03)
    focus = build_wrapped_slots(135, 0.0, delta2_mode="strategic", max_slots=96)
    p = get_puzzle(135)

    lines.append(f"- FUSED R2: **{fused:.1f}**")
    lines.append(f"- TRAILING R2: **{tr2}** ({(tr2/fused-1)*100:+.2f}% vs FUSED)")
    lines.append(f"- TRAILING Δ2: **{td2:,}**")
    lines.append(f"- Quick window ±1%: **{qlo}–{qhi}** ({qhi-qlo+1} values)")
    lines.append(f"- Normal window ±3%: **{nlo}–{nhi}** ({nhi-nlo+1} values)")
    lines.append(f"- TRAILING in quick window: **{qlo <= tr2 <= qhi}**")
    lines.append(f"- TRAILING in normal window: **{nlo <= tr2 <= nhi}**")
    lines.append(f"- Focus slots: **{len(focus)}**")
    lines.append(f"- phase3_mode (TRAILING R1): **{phase3_mode(tr2**3+tc2*tr2**2+td2, 135)}**")
    lines.append("")

    lines.append("**Focus anchor R2 values:**")
    for _, r2, label in research_r2_anchors(135, 0.0, anchors_only=True):
        lines.append(f"- {label}: R2={r2}")
    lines.append("")

    lines.append("| id | R2 | C2 | Δ2 | C1 | mode | ops≈ |")
    lines.append("|----|-----|-----|-----|-----|------|------|")
    for s in focus[:12]:
        lines.append(
            f"| {s['id']} | {s['r2']} | {s['c2']} | {s['delta2']:,} | {s['c1']} | "
            f"{s['phase3_mode']} | 2^{s['wrapped_ops_bits']} |"
        )
    lines.append("")
    return lines


def check_phase2_s3() -> list[str]:
    lines = ["## 9. Phase 2 + S3 level-3 validation", ""]
    from kangaroo_solver.phase2 import feasible_delta2_interval
    from kangaroo_solver.research import trailing_level3, research_r2_s3_anchors

    s3, g3, d3, tr2 = trailing_level3()
    lines.append(f"- TRAILING level-3: S3={s3} γ3={g3} δ3={d3} → R2={tr2}")
    lines.append(f"- S3 formula N=135: **{s3_deterministic(135)}**")
    anchors = research_r2_s3_anchors(135, full_bands=False)
    lines.append(f"- S3 focus anchors: **{len(anchors)}** R2 values")
    lines.append("")

    p = get_puzzle(130)
    if p and p.private_key:
        k = int(p.private_key, 16)
        r1, _, _ = decompose_level1(k)
        r2, c2, d2 = decompose_level2(r1)
        s3t, g3t, d3t = decompose_level3(r2)
        iv = feasible_delta2_interval(r2, c2, p.range_min, p.range_max)
        in_iv = iv and iv[0] <= d2 <= iv[1]
        lines.append(f"- #130 true Δ2={d2:,} in feasible interval {iv}: **{in_iv}**")
        lines.append(f"- #130 level-3: S3={s3t} γ3={g3t} δ3={d3t} (formula S3={s3_deterministic(130)})")
    lines.append("")
    return lines


def check_high_n_tiers() -> list[str]:
    lines = ["## 7. High-N tier coverage (N≥105 only)", ""]
    tiers = [
        ("quick ±1%", 0.01, False),
        ("normal ±3%", 0.03, False),
        ("wide ±5%", 0.05, False),
    ]
    hit_counts = {t[0]: 0 for t in tiers}
    total = 0
    rows = []
    for p in load_puzzles():
        if not p.private_key or p.number < 105:
            continue
        k = int(p.private_key, 16)
        r1, _, _ = decompose_level1(k)
        r2, _, _ = decompose_level2(r1)
        pred = fused_r2(p.number)
        err = (r2 - pred) / pred * 100 if pred else 0
        cols = []
        for name, pct, ao in tiers:
            ok = tier_covers_r2(r2, p.number, pct, anchors_only=ao)
            cols.append("✓" if ok else "✗")
            if ok:
                hit_counts[name] += 1
        total += 1
        rows.append(f"| {p.number} | {r2:,} | {pred:.0f} | {err:+.1f}% | " + " | ".join(cols) + " |")

    lines.append("| N | R2 true | FUSED | err% | " + " | ".join(t[0] for t in tiers) + " |")
    lines.append("|---|---------|-------|------|" + "|".join(["---"] * len(tiers)) + "|")
    lines.extend(rows)
    lines.append("")
    for name, c in hit_counts.items():
        lines.append(f"- {name}: **{c}/{total}** ({100*c/total:.1f}%)")
    lines.append("")
    lines.append("Note: #130 true R2=21782 is in quick/normal, not focus anchors.")
    lines.append("")
    return lines


def check_live_selftest() -> list[str]:
    lines = ["## 8. Live D1 kangaroo proof", ""]
    import subprocess
    import sys

    r = subprocess.run(
        [sys.executable, "analyze_ctheory_puzzle135.py", "--self-test"],
        capture_output=True,
        text=True,
        cwd=Path(__file__).resolve().parent,
        timeout=120,
    )
    lines.append("```")
    lines.append(r.stdout.strip() or r.stderr.strip())
    lines.append("```")
    lines.append("")
    lines.append("✓ PASSED" if r.returncode == 0 else "✗ FAILED")
    lines.append("")
    lines.append(
        "Narrow-band D1 on #130 (±5 around true D1). "
        "Full [0,R1²) search requires GPU (~2^45.6 ops for #130, ~2^46 for #135)."
    )
    lines.append("")
    return lines


def live_d1_proof(n: int, max_steps: int) -> list[str]:
    lines = [f"## 9. Optional live D1 proof (puzzle #{n})", ""]
    p = get_puzzle(n)
    if not p or not p.private_key or not p.public_key:
        lines.append(f"SKIP: puzzle #{n} unavailable")
        return lines

    k_true = int(p.private_key, 16)
    r1, c1, d1 = decompose_level1(k_true)
    dlo, dhi, budget = d1_kangaroo_budget(r1)
    steps = min(max_steps, budget)
    ops = kangaroo_ops(math.log2(r1 * r1))

    lines.append(f"- R1={r1:,} C1={c1} D1={d1:,}")
    lines.append(f"- Full D1 search: [0, R1²) ops≈2^{math.log2(ops):.2f}")
    lines.append(f"- Running with max_steps={steps:,} ({100*steps/ops:.2f}% of expected ops)")
    lines.append("")

    t0 = time.time()
    hit = d1_kangaroo(
        p.public_key, r1, c1, dlo, dhi,
        max_wild_steps=steps, seed=n,
    )
    elapsed = time.time() - t0

    if hit == k_true:
        lines.append(f"✓ **SOLVED** k={hit:#x} in {elapsed:.1f}s")
    elif hit:
        lines.append(f"✗ Wrong key {hit:#x} in {elapsed:.1f}s")
    else:
        lines.append(f"✗ Miss in {elapsed:.1f}s (may need more steps — expected ~2^{math.log2(ops):.1f})")
    lines.append("")
    return lines


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--live", type=int, default=0, help="Run live D1 proof on puzzle N (e.g. 75)")
    ap.add_argument("--max-steps", type=int, default=50_000_000)
    ap.add_argument("-o", type=Path, default=REPORT)
    args = ap.parse_args()

    sections = [
        "# C-Theory Confidence Report — Double-Check\n",
        f"Generated validation for puzzle #135 pipeline.\n",
        *check_sqrt_law(),
        *check_tier_coverage(),
        *check_delta2_estimates(),
        *check_step_budgets(),
        *check_puzzle135(),
        *check_gpu_cost(),
        *check_high_n_tiers(),
        *check_live_selftest(),
        *check_phase2_s3(),
    ]

    if args.live:
        sections.extend(live_d1_proof(args.live, args.max_steps))

    report = "\n".join(sections)
    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(report)
    print(report)
    print(f"\nWrote {args.o}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
