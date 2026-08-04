#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════
# --- agentflow:file-semantics ---
# SPEC-ID:     KANGAROO/PUZZLE/ANALYZE_PUZZLE140_BREAKDOWN
# SYSTEM:      KANGAROO — registry subsystem PUZZLE
# OUTCOME:     REJECTED
# TIER:        —
# SUMMARY:     Related pytest module failed or missing.
# EVIDENCE:
#   - [FAIL] pytest: no related test module found
#   - [PASS] probe: --help exit 0
# UPDATED:     2026-08-02T12:30:56Z by agentflow.characterize
# --- end:file-semantics ---
# ═══════════════════════════════════════════════════════════════
"""
Hierarchical search-space breakdown for puzzle #140 (and high-N puzzles).

Documents every C-Theory dimension, honest slot/GPU-hour costs, and wave tiers.
Use decomposed (S3, γ3) from ``decompose_level3`` — not deterministic S3 anchor bands.

  python3 analyze_puzzle140_breakdown.py
  python3 analyze_puzzle140_breakdown.py --puzzle 140 -o output/puzzle140_search_breakdown.md
"""

from __future__ import annotations

import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

from kangaroo_solver.ctheory import (
    decompose_level3,
    d1_kangaroo_required_ops,
    fused_r2,
    kangaroo_ops,
)
from kangaroo_solver.d1_narrowing import d1_kangaroo_ops_bits, narrowed_d1_interval
from kangaroo_solver.phase2 import enumerate_feasible_delta2
from kangaroo_solver.puzzle_db import get_puzzle
from research.ctheory.predict_puzzle import predict_r2_center
from kangaroo_solver.research import (
    c1_search_order,
    enumerate_feasible_r2_lattice,
    rank_feasible_r2_by_fused,
    resolve_narrowed_r2,
    strategic_delta2_hints,
    summarize_narrowing_ladder,
)

# Measured RTX 4090 throughput on RunPod (RCKangaroo cmake build).
GH_PER_GPU = 14e9
USD_PER_GPU_HOUR = 0.50


def _slot_hours(r1: int, c1: int, k_lo: int, k_hi: int) -> float:
    iv = narrowed_d1_interval(r1, c1, k_lo, k_hi, "high_n_minmax")
    ops = 2 ** d1_kangaroo_ops_bits(iv.d1_lo, iv.d1_hi)
    return ops / (GH_PER_GPU * 3600)


def count_strategic_slots(
    r2_values: list[int],
    n: int,
    k_lo: int,
    k_hi: int,
    *,
    c1_values: tuple[int, ...] = (0,),
    max_hints_per_r2: int | None = None,
) -> tuple[int, float]:
    """Slots = (R2, C2=0, Δ2 hint, C1) with D1 kangaroo cost summed."""
    slots = 0
    hours = 0.0
    for r2 in r2_values:
        hints = strategic_delta2_hints(r2, 0, k_lo, k_hi, n)
        pairs = list(
            enumerate_feasible_delta2(
                r2,
                0,
                k_lo,
                k_hi,
                hints=hints,
                hints_only=True,
                max_results=max_hints_per_r2,
            )
        )
        for _, r1 in pairs:
            for c1 in c1_values:
                slots += 1
                hours += _slot_hours(r1, c1, k_lo, k_hi)
    return slots, hours


def decomp_groups(lattice: tuple[int, ...]) -> dict[tuple[int, int], list[int]]:
    groups: dict[tuple[int, int], list[int]] = defaultdict(list)
    for r2 in lattice:
        s3, g3, _ = decompose_level3(r2)
        groups[(s3, g3)].append(r2)
    return dict(groups)


def representative_d1_ops_bits(
    n: int,
    r2: int,
    k_lo: int,
    k_hi: int,
) -> float:
    """D1 ops bits for the first feasible strategic slot at a representative R2."""
    hints = strategic_delta2_hints(r2, 0, k_lo, k_hi, n)
    pair = next(
        enumerate_feasible_delta2(
            r2, 0, k_lo, k_hi, hints=hints, hints_only=True, max_results=1,
        ),
        None,
    )
    if pair is None:
        return 0.0
    _, r1 = pair
    return round(math.log2(d1_kangaroo_required_ops(r1)), 2)


def wave_definitions(n: int, lattice: tuple[int, ...], fused: float) -> list[tuple[str, list[int]]]:
    groups = decomp_groups(lattice)
    fused_r = int(round(fused))
    waves: list[tuple[str, list[int]]] = [
        ("W1 — FUSED exact (1 R2)", [fused_r]),
        (
            "W2 — FUSED±0.5%",
            [r for r in lattice if abs(r - fused) / fused <= 0.005],
        ),
        (
            "W3 — FUSED±1%",
            [r for r in lattice if abs(r - fused) / fused <= 0.01],
        ),
        (
            "W4 — decomp S3=36 γ3=0 (FUSED neighborhood)",
            groups.get((36, 0), []),
        ),
        (
            "W5 — decomp γ3=2 (sequence prior)",
            [r for r in lattice if decompose_level3(r)[1] == 2],
        ),
        ("W6 — narrow two_phase preset", list(resolve_narrowed_r2(n, "two_phase"))),
        ("W7 — full feasible lattice", list(lattice)),
    ]
    return waves


def render_md(
    n: int,
    *,
    lattice: tuple[int, ...],
    fused: float,
    waves: list[tuple[str, list[int]]],
    groups: dict[tuple[int, int], list[int]],
    ladder: list[dict],
    k_lo: int,
    k_hi: int,
    blend_center: int,
) -> str:
    center = int(round(fused))
    s3_c, g3_c, d3_c = decompose_level3(center)
    ranked = rank_feasible_r2_by_fused(n)
    blend_rank = next((r for r in ranked if r["r2"] == blend_center), None)
    s3_b, g3_b, d3_b = decompose_level3(blend_center)

    lines = [
        f"# Puzzle #{n} — hierarchical search breakdown",
        "",
        "Goal: decompose the hunt into **waves** with honest GPU-hour costs.",
        "Use **decomposed** `(S3, γ3)` from `decompose_level3(R2)` — the deterministic",
        f"S3 anchor ({center}) can disagree with the true decomposition near band edges.",
        "",
        "## Dimension ladder (what is free vs expensive)",
        "",
        "| Level | Variable | Domain | #140 status |",
        "|-------|----------|--------|-------------|",
        "| 0 | Puzzle range | 2^139 | fixed |",
        "| 1 | S4, S5 | deterministic | S4=3, S5=1 |",
        "| 2 | S3 anchor | floor(2^((N-1)/27)) | anchor=35; **decomp may be 36** |",
        "| 3 | R2 | feasible lattice | **3,571** values |",
        "| 4 | C2 | {0,1,2} | **0 only** (N≥130) |",
        f"| 5 | Δ2 | [0, R2²) per R2 | ~2^{math.log2(max(1, round(fused) ** 2)):.1f}; "
        f"**empirically uniform**; strategic hints cover "
        f"~{85 / max(1, round(fused) ** 2):.1e} — not a narrowing |",
        "| 6 | C1 | {0,1,2} | try **0 first** (#135 lesson) |",
        "| 7 | D1 | [0, R1²) kangaroo | **~2^47** ops/slot (narrow preset: ~2^46) |",
        "",
        "## Critical #140 correction",
        "",
        f"- **FUSED R2** = {fused:,.1f} → decomposes as **S3={s3_c}, γ3={g3_c}, δ3={d3_c}**",
        f"- Blend center R2≈{blend_center:,} is **rank {blend_rank['rank'] if blend_rank else '?'}** "
        f"({blend_rank['fused_distance_pct'] if blend_rank else '?'}% from FUSED) "
        f"and decomposes as **S3={s3_b}, γ3={g3_b}, δ3={d3_b}** — not γ3=3.",
        "- Anchor-band `iter_r2_from_g3_band(S3=35, γ3=3)` overlaps this blend center but that is the",
        "  **wrong** γ3 for the integer decomposition. Filter by `decompose_level3`, not anchor bands.",
        "",
        "## Decomposed (S3, γ3) groups in feasible lattice",
        "",
        "| S3 | γ3 | R2 count | Notes |",
        "|----|----|---------:|-------|",
    ]
    for (s3, g3), r2s in sorted(groups.items()):
        note = ""
        if (s3, g3) == (s3_c, g3_c):
            note = "FUSED lands here"
        elif s3 == 36 and g3 == 0:
            note = "dominant near FUSED"
        lines.append(f"| {s3} | {g3} | {len(r2s):,} | {note} |")

    lines += [
        "",
        f"Full lattice: **{len(lattice):,}** R2 → naive (R2×C1) = **{len(lattice) * len(c1_search_order(n)):,}** slots",
        "",
        "## R2 narrowing presets (LOO on N≥75)",
        "",
        "| Preset | R2 count | LOO |",
        "|--------|----------|-----|",
    ]
    for row in ladder:
        lines.append(
            f"| `{row['preset']}` | {row['r2_count']:,} | "
            f"{row['loo_hits']}/{row['loo_total']} ({row['loo_pct']}%) |"
        )

    lines += [
        "",
        "## Wave tiers (C1=0, strategic Δ2, D1 narrow preset)",
        "",
        "| Wave | R2 | Slots | GPU-hours | 96-GPU days | Est. cost @ $0.50/GPU-h |",
        "|------|---:|------:|----------:|------------:|------------------------:|",
    ]
    for name, r2s in waves:
        slots, hours = count_strategic_slots(r2s, n, k_lo, k_hi, c1_values=(0,))
        days96 = hours / 96 / 24
        cost = hours * USD_PER_GPU_HOUR
        lines.append(
            f"| {name} | {len(r2s):,} | {slots:,} | {hours:,.0f} | {days96:.1f} | ${cost:,.0f} |"
        )

    lines += [
        "",
        "### Same waves with **5 Δ2 hints/R2** cap (aggressive narrowing)",
        "",
        "| Wave | Slots | GPU-hours | 96-GPU days |",
        "|------|------:|----------:|------------:|",
    ]
    for name, r2s in waves[:5]:
        slots, hours = count_strategic_slots(
            r2s, n, k_lo, k_hi, c1_values=(0,), max_hints_per_r2=5,
        )
        lines.append(f"| {name} | {slots:,} | {hours:,.0f} | {hours / 96 / 24:.1f} |")

    lines += [
        "",
        "## Δ2 coverage & honest odds",
        "",
        "With Δ2 empirically uniform conditional on R2, discrete hints cover only "
        "their literal fraction of the Δ2 domain. Probabilities below use the "
        "wave's representative R2² and the full lattice size.",
        "",
        "| Wave | R2 count | Hints/slots | Δ2 coverage per R2 | P(true (R2,Δ2) in wave \\| Δ2 uniform) |",
        "|------|---------:|------------:|-------------------:|-----------------------------------------:|",
    ]
    for name, r2s in waves:
        slots, _ = count_strategic_slots(r2s, n, k_lo, k_hi, c1_values=(0,))
        representative_wave_r2 = max(1, round(sum(r2s) / len(r2s))) if r2s else 1
        wave_domain = len(r2s) * representative_wave_r2 ** 2
        coverage = slots / wave_domain if wave_domain else 0.0
        probability = (
            slots / (len(lattice) * representative_wave_r2 ** 2)
            if lattice else 0.0
        )
        lines.append(
            f"| {name} | {len(r2s):,} | {slots:,} | {coverage:.2e} | {probability:.2e} |"
        )

    representative_r2 = max(1, round(fused))
    d1_bits = representative_d1_ops_bits(n, representative_r2, k_lo, k_hi)
    plain_ops = kangaroo_ops(n - 1)
    plain_hours = plain_ops / (GH_PER_GPU * 3600)
    naive_bits = math.log2(max(1, len(lattice) * representative_r2 ** 2)) + d1_bits
    lines += [
        "",
        f"**Baseline:** plain interval kangaroo = **2^{math.log2(plain_ops):.2f} ops** "
        f"and **{plain_hours:,.0f} GPU-hours** at {GH_PER_GPU / 1e9:.0f}e9 ops/GPU-s "
        "(honest floor).",
        f"Naive C-Theory Δ2 enumeration ≈ **2^{naive_bits:.2f} ops** "
        f"(lattice size × representative R2² × 2^{d1_bits:.2f} D1 ops).",
        "",
        "## Recommended execution order",
        "",
        "1. **W1** — single FUSED R2 and strategic Δ2 hints are a long-shot bet, "
        "not a reduction; for #140, 85 hints imply roughly 1-in-26.5M odds "
        "conditional on the correct R2.",
        "2. If pursuing the bet, use W2/W3 or the 5-hint cap only as explicitly "
        "budgeted additional long-shot slots; their Δ2 coverage remains tiny.",
        "3. Do not interpret W6/W7 slot totals as exhaustive coverage unless Δ2 is "
        "actually enumerated across each R2.",
        "4. The plain-kangaroo baseline is ~2^70.5 ops for #140; C-Theory only wins "
        "if the key has predicted low-complexity Δ2 structure, which solved keys "
        "do not show.",
        "",
        "Stack **D1 two-phase** (`high_n_minmax` then complement) per slot for ~54% width cut;",
        "LOO 6/6 on N=105–130 calibration tier.",
        "",
        "## What cannot be narrowed further (honest floor)",
        "",
        "- **D1 kangaroo** ~2^47 ops/slot is the hard floor; wrapped CT is falsified at N≥105.",
        "- **Δ2** is empirically uniform on [0, R2²); strategic hints are long-shot "
        "bets, not a search-space reduction.",
        "- **Pubkey** does not eliminate wrong (R2, Δ2) before D1 solve — Q = P − (R1³+C1·R1²)·G still needs kangaroo.",
        "",
        "## Budget reality ($27 RunPod balance)",
        "",
        "At ~$0.50/GPU-h, $27 buys **~54 GPU-hours** ≈ **18 slots** on one RTX 4090.",
        "Run **W1 on 1 GPU** (~242 GPU-h full hints) or **W1 with top-5 Δ2 hints** (~14 GPU-h).",
        "Do not deploy 96 GPUs until a wave completes without hit.",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--puzzle", type=int, default=140)
    ap.add_argument("-o", type=Path, default=Path("output/puzzle140_search_breakdown.md"))
    ap.add_argument("--json", type=Path, default=Path("output/puzzle140_search_breakdown.json"))
    args = ap.parse_args()

    n = args.puzzle
    p = get_puzzle(n)
    if not p:
        raise SystemExit(f"puzzle #{n} not found")

    lattice = enumerate_feasible_r2_lattice(n)
    fused = fused_r2(n)
    groups = decomp_groups(lattice)
    waves = wave_definitions(n, lattice, fused)
    ladder = summarize_narrowing_ladder(n)

    blend_center = int(round(predict_r2_center(n)["center"]))
    report = render_md(
        n,
        lattice=lattice,
        fused=fused,
        waves=waves,
        groups=groups,
        ladder=ladder,
        k_lo=p.range_min,
        k_hi=p.range_max,
        blend_center=blend_center,
    )
    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(report)

    payload = {
        "puzzle": n,
        "lattice_r2_count": len(lattice),
        "fused_r2": fused,
        "decomp_groups": {f"S{s3}_g{g3}": len(v) for (s3, g3), v in groups.items()},
        "waves": [
            {
                "name": name,
                "r2_count": len(r2s),
                **dict(zip(
                    ("slots_c1_0", "gpu_hours"),
                    count_strategic_slots(r2s, n, p.range_min, p.range_max, c1_values=(0,)),
                )),
            }
            for name, r2s in waves
        ],
        "narrowing_ladder": ladder,
    }
    args.json.write_text(json.dumps(payload, indent=2))

    print(report)
    print(f"Wrote {args.o} and {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
