#!/usr/bin/env python3
"""
Blind simulation: would the current hunt pipeline recover solved keys?

For each known private key (pubkey puzzles), pretends we only know N and pubkey,
then checks whether build_research_jobs + strategic_delta2_hints would include
the true (R2, C2, Δ2, C1) before any GPU D1 work.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path

from kangaroo_solver.ctheory import decompose_level1, decompose_level2
from kangaroo_solver.phase2 import enumerate_feasible_delta2
from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.research import (
    DEFAULT_DELTA2_HINTS_MAX,
    build_research_jobs,
    c1_search_order,
    strategic_delta2_hints,
)
from kangaroo_solver.wrapped_export import tier_r2_pct


@dataclass
class HuntSimResult:
    n: int
    r2: int
    c2: int
    delta2: int
    c1: int
    tier: str
    r2_job_hit: bool
    delta2_hint_hit: bool
    delta2_hint_rank: int | None
    c1_order_hit: bool
    c1_order_rank: int | None
    full_slot_hit: bool


def simulate_one(
    n: int,
    k: int,
    *,
    tier: str,
    max_delta2: int = DEFAULT_DELTA2_HINTS_MAX,
    exclude_n: int | None = None,
) -> HuntSimResult:
    r1, c1, _ = decompose_level1(k)
    r2, c2, delta2 = decompose_level2(r1)

    p = next(t for t in load_puzzles() if t.number == n)
    lo, hi = p.range_min, p.range_max
    pct = tier_r2_pct(tier)  # type: ignore[arg-type]

    jobs = build_research_jobs(n, pct)
    job_keys = {(j[1], j[2]) for j in jobs}
    r2_job_hit = (r2, c2) in job_keys

    hints = strategic_delta2_hints(r2, c2, lo, hi, n, exclude_n=exclude_n)
    hint_rank = next((i for i, d in enumerate(hints) if d == delta2), None)
    delta2_hint_hit = hint_rank is not None and hint_rank < max_delta2

    c1_order = c1_search_order(n)
    c1_order_hit = c1 in c1_order
    c1_order_rank = c1_order.index(c1) if c1_order_hit else None

    full_slot_hit = r2_job_hit and delta2_hint_hit and c1_order_hit

    return HuntSimResult(
        n=n,
        r2=r2,
        c2=c2,
        delta2=delta2,
        c1=c1,
        tier=tier,
        r2_job_hit=r2_job_hit,
        delta2_hint_hit=delta2_hint_hit,
        delta2_hint_rank=hint_rank,
        c1_order_hit=c1_order_hit,
        c1_order_rank=c1_order_rank,
        full_slot_hit=full_slot_hit,
    )


def run_oracle_delta2_test(*, min_n: int = 105) -> dict[str, float | int]:
    """Given correct (R2,C2), does strategic Δ2 include true value in top-N?"""
    hits = top16 = total = 0
    for p in sorted(load_puzzles(), key=lambda x: x.number):
        if not p.private_key or p.number < min_n:
            continue
        k = int(p.private_key, 16)
        r1, _, _ = decompose_level1(k)
        r2, c2, d2 = decompose_level2(r1)
        hints = strategic_delta2_hints(
            r2, c2, p.range_min, p.range_max, p.number, exclude_n=p.number,
        )
        total += 1
        if d2 in hints:
            hits += 1
            if hints.index(d2) < DEFAULT_DELTA2_HINTS_MAX:
                top16 += 1
    return {
        "puzzles": total,
        "hint_hit_pct": round(100 * hits / max(total, 1), 1),
        "top16_pct": round(100 * top16 / max(total, 1), 1),
    }


def simulate_capped_slots(n: int, k: int, *, tier: str = "focus", max_slots: int = 128) -> bool:
    """Would the capped GPU export include the true (R2,C2,Δ2,C1) slot?"""
    from kangaroo_solver.wrapped_export import build_focus_slots, build_wrapped_slots, tier_r2_pct

    if tier == "focus":
        slots = build_focus_slots(n, max_slots=max_slots, exclude_n=n)
    else:
        pct = tier_r2_pct(tier)  # type: ignore[arg-type]
        slots = build_wrapped_slots(
            n, pct, delta2_mode="strategic", max_slots=max_slots, exclude_n=n,
        )
    r1, c1, _ = decompose_level1(k)
    r2, c2, delta2 = decompose_level2(r1)
    return any(
        s["r2"] == r2 and s["c2"] == c2 and s["delta2"] == delta2 and s["c1"] == c1
        for s in slots
    )


def run_backtest(
    *,
    min_n: int = 67,
    tiers: tuple[str, ...] = ("minimal", "focus", "normal"),
    max_delta2: int = DEFAULT_DELTA2_HINTS_MAX,
) -> dict:
    rows: list[HuntSimResult] = []
    for p in sorted(load_puzzles(), key=lambda x: x.number):
        if not p.private_key or not p.public_key or p.number < min_n:
            continue
        k = int(p.private_key, 16)
        for tier in tiers:
            if tier == "minimal" and p.number != 135:
                continue
            if tier == "minimal":
                from kangaroo_solver.research import trailing_prime_hypothesis

                tr2, tc2, td2, tc1 = trailing_prime_hypothesis()
                r1, c1, _ = decompose_level1(k)
                r2, c2, delta2 = decompose_level2(r1)
                hit = r2 == tr2 and c2 == tc2 and delta2 == td2 and c1 == tc1
                rows.append(
                    HuntSimResult(
                        n=p.number,
                        r2=r2,
                        c2=c2,
                        delta2=delta2,
                        c1=c1,
                        tier=tier,
                        r2_job_hit=r2 == tr2 and c2 == tc2,
                        delta2_hint_hit=delta2 == td2,
                        delta2_hint_rank=0 if delta2 == td2 else None,
                        c1_order_hit=c1 == tc1,
                        c1_order_rank=0 if c1 == tc1 else None,
                        full_slot_hit=hit,
                    )
                )
                continue
            rows.append(
                simulate_one(
                    p.number,
                    k,
                    tier=tier,
                    max_delta2=max_delta2,
                    exclude_n=p.number,
                )
            )

    by_tier: dict[str, dict[str, float | int]] = {}
    for tier in tiers:
        subset = [r for r in rows if r.tier == tier]
        n = len(subset) or 1
        by_tier[tier] = {
            "puzzles": len(subset),
            "r2_job_pct": round(100 * sum(r.r2_job_hit for r in subset) / n, 1),
            "delta2_hint_pct": round(100 * sum(r.delta2_hint_hit for r in subset) / n, 1),
            "c1_order_pct": round(100 * sum(r.c1_order_hit for r in subset) / n, 1),
            "full_slot_pct": round(100 * sum(r.full_slot_hit for r in subset) / n, 1),
        }

    capped_hits = 0
    capped_total = 0
    for p in sorted(load_puzzles(), key=lambda x: x.number):
        if not p.private_key or not p.public_key or p.number < 105:
            continue
        capped_total += 1
        if simulate_capped_slots(p.number, int(p.private_key, 16), tier="focus"):
            capped_hits += 1

    return {
        "min_n": min_n,
        "max_delta2_hints": max_delta2,
        "oracle_delta2": run_oracle_delta2_test(min_n=105),
        "capped_focus_96": {
            "puzzles": capped_total,
            "hit_pct": round(100 * capped_hits / max(capped_total, 1), 1),
        },
        "summary": by_tier,
        "results": [asdict(r) for r in rows],
    }


def format_report(data: dict) -> str:
    lines = [
        "# C-Theory hunt pipeline — blind backtest",
        "",
        f"Keys tested: N≥{data['min_n']} with pubkey. "
        f"Δ2 cap = {data['max_delta2_hints']} hints per (R2,C2).",
        "",
        "## Oracle Δ2 test (correct R2,C2 given)",
        "",
        f"- N≥105: **{data['oracle_delta2']['top16_pct']}%** in top-{data['max_delta2_hints']} hints "
        f"({data['oracle_delta2']['hint_hit_pct']}% anywhere in hint list)",
        "",
        "## Capped focus export (128 GPU slots, N≥105)",
        "",
        f"- True slot in top-96: **{data['capped_focus_96']['hit_pct']}%** "
        f"({data['capped_focus_96']['puzzles']} puzzles)",
        "",
        "Focus tier uses FUSED ±3% with diverse GPU slot capping (see `wrapped_export.cap_slots_diverse`).",
        "",
        "## Summary by tier (full blind)",
        "",
        "| Tier | Puzzles | R2 job | Δ2 hint | C1 order | Full slot |",
        "|------|---------|--------|---------|----------|-----------|",
    ]
    for tier, s in data["summary"].items():
        lines.append(
            f"| {tier} | {s['puzzles']} | {s['r2_job_pct']}% | "
            f"{s['delta2_hint_pct']}% | {s['c1_order_pct']}% | {s['full_slot_pct']}% |"
        )

    lines.extend(["", "## High-N detail (N≥105)", ""])
    lines.append("| N | Tier | R2 | Δ2 rank | C1 rank | Full |")
    lines.append("|---|------|----|---------|---------|------|")
    for r in data["results"]:
        if r["n"] < 105:
            continue
        dr = r["delta2_hint_rank"]
        cr = r["c1_order_rank"]
        lines.append(
            f"| {r['n']} | {r['tier']} | {'✓' if r['r2_job_hit'] else '✗'} | "
            f"{dr if dr is not None else '—'} | {cr if cr is not None else '—'} | "
            f"{'✓' if r['full_slot_hit'] else '✗'} |"
        )

    misses = [r for r in data["results"] if not r["full_slot_hit"] and r["tier"] == "focus"]
    if misses:
        lines.extend(["", "## Focus-tier misses", ""])
        for r in misses:
            lines.append(
                f"- N={r['n']}: R2={'✓' if r['r2_job_hit'] else '✗'} "
                f"Δ2={'✓' if r['delta2_hint_hit'] else '✗'} "
                f"C1 rank={r['c1_order_rank']}"
            )
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--min-n", type=int, default=67)
    ap.add_argument("--max-delta2", type=int, default=DEFAULT_DELTA2_HINTS_MAX)
    ap.add_argument("-o", type=Path, default=Path("output/ctheory_hunt_backtest.json"))
    ap.add_argument("--md", type=Path, default=Path("output/ctheory_hunt_backtest.md"))
    args = ap.parse_args()

    data = run_backtest(min_n=args.min_n, max_delta2=args.max_delta2)
    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(json.dumps(data, indent=2))
    args.md.write_text(format_report(data))

    print(format_report(data))
    print(f"Wrote {args.o} and {args.md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
