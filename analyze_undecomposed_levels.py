#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════
# --- agentflow:file-semantics ---
# SPEC-ID:     RESEARCH/ANALYSIS/ANALYZE_UNDECOMPOSED_LEVELS
# SYSTEM:      RESEARCH — registry subsystem ANALYSIS
# OUTCOME:     VERIFIED_METHOD
# TIER:        I
# SUMMARY:     Pytest passed and CLI --help probe succeeded.
# EVIDENCE:
#   - [PASS] pytest: 4 passed in 0.11s (tests/test_undecomposed_levels.py)
#   - [PASS] probe: --help exit 0
# UPDATED:     2026-08-02T12:31:05Z by agentflow.characterize
# --- end:file-semantics ---
# ═══════════════════════════════════════════════════════════════
"""
Map C-Theory's *undecomposed* remainder levels and one-step further decomp.

After ``decompose_full()`` (and optional levels 6–8), each cubic level leaves a
remainder digit (D1, Δ2, δ3, …) that the hunt treats as an opaque coordinate.
This script catalogs those remainders on the 82-key corpus, applies one
``decompose_remainder()`` step to each, and reports whether further recursion
could ever shrink search work (it cannot — see entropy product).

Usage:
  python3 analyze_undecomposed_levels.py
  python3 analyze_undecomposed_levels.py --puzzle 135
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path

from kangaroo_solver.ctheory import (
    decompose_extended,
    decompose_full,
    decompose_remainder,
    reconstruct_remainder,
)
from kangaroo_solver.puzzle_db import load_puzzles

K135 = 0x6D9392A16883F90903D5F78DA57AF07EB2

# Standard 5-level remainders + extended anchor remainders (levels 6–8).
REMAINDER_LEVELS: tuple[tuple[str, str, str], ...] = (
    ("L1", "D1", "d1"),
    ("L2", "Δ2", "delta2"),
    ("L3", "δ3", "delta3"),
    ("L4", "δ4", "delta4"),
    ("L5", "δ5", "delta5"),
    ("L6", "δ6", "delta6"),
    ("L7", "δ7", "delta7"),
    ("L8", "δ8", "delta8"),
)

PARENT_R: dict[str, str] = {
    "d1": "r1",
    "delta2": "r2",
    "delta3": "s3",
    "delta4": "s4",
    "delta5": "s5",
    "delta6": "s6",
    "delta7": "s7",
    "delta8": "s8",
}


@dataclass(frozen=True)
class RemainderStep:
    level: str
    symbol: str
    field: str
    value: int
    parent_r: int
    parent_r_sq: int
    value_bits: int
    fill_ratio: float  # value / parent_r²
    recursable: bool
    sub_r0: int
    sub_c0: int
    sub_eps: int
    sub_r0_bits: int
    sub_eps_bits: int
    sub_product_bits: float
    orig_range_bits: float
    entropy_grows: bool


def key_of(puzzle_number: int, private_key: str | None) -> int | None:
    if puzzle_number == 135:
        return K135
    return int(private_key, 16) if private_key else None


def remainder_step(
    level: str,
    symbol: str,
    field: str,
    value: int,
    parent_r: int,
) -> RemainderStep:
    parent_r_sq = parent_r * parent_r
    fill = value / parent_r_sq if parent_r_sq else 0.0
    recursable = value > 3
    if recursable:
        r0, c0, eps = decompose_remainder(value)
        assert reconstruct_remainder(r0, c0, eps) == value
        sub_product = 3 * max(1, r0 + 1) * max(1, r0 * r0)
        orig_range = max(1, parent_r_sq)
    else:
        r0, c0, eps = 0, 0, value
        sub_product = max(1, value + 1)
        orig_range = max(1, parent_r_sq) if parent_r > 0 else max(1, value + 1)

    return RemainderStep(
        level=level,
        symbol=symbol,
        field=field,
        value=value,
        parent_r=parent_r,
        parent_r_sq=parent_r_sq,
        value_bits=value.bit_length(),
        fill_ratio=round(fill, 4),
        recursable=recursable,
        sub_r0=r0,
        sub_c0=c0,
        sub_eps=eps,
        sub_r0_bits=r0.bit_length() if r0 else 0,
        sub_eps_bits=eps.bit_length() if eps else 0,
        sub_product_bits=round(math.log2(sub_product), 1),
        orig_range_bits=round(math.log2(orig_range), 1),
        entropy_grows=sub_product > orig_range,
    )


def steps_for_key(k: int, *, max_level: int = 8) -> list[RemainderStep]:
    ext = decompose_extended(k, max_level=max_level)
    out: list[RemainderStep] = []
    for level, symbol, field in REMAINDER_LEVELS:
        if field not in ext:
            continue
        parent_field = PARENT_R[field]
        if parent_field not in ext:
            continue
        out.append(
            remainder_step(level, symbol, field, ext[field], ext[parent_field])
        )
    return out


def corpus_summary(*, min_n: int = 1, max_level: int = 8) -> dict:
    by_field: dict[str, list[RemainderStep]] = {}
    for p in load_puzzles():
        if p.number < min_n:
            continue
        k = key_of(p.number, p.private_key)
        if k is None:
            continue
        for step in steps_for_key(k, max_level=max_level):
            by_field.setdefault(step.field, []).append(step)

    summary: dict[str, dict] = {}
    for field, rows in by_field.items():
        fills = [r.fill_ratio for r in rows]
        c0_counts = [0, 0, 0]
        recursable = sum(1 for r in rows if r.recursable)
        grows = sum(1 for r in rows if r.entropy_grows)
        for r in rows:
            if r.recursable and 0 <= r.sub_c0 <= 2:
                c0_counts[r.sub_c0] += 1
        summary[field] = {
            "level": rows[0].level if rows else "",
            "symbol": rows[0].symbol if rows else "",
            "n_keys": len(rows),
            "recursable": recursable,
            "entropy_grows_after_one_step": grows,
            "fill_ratio_mean": round(sum(fills) / len(fills), 4) if fills else 0,
            "fill_ratio_min": round(min(fills), 4) if fills else 0,
            "fill_ratio_max": round(max(fills), 4) if fills else 0,
            "value_bits_mean": round(
                sum(r.value_bits for r in rows) / len(rows), 1
            ) if rows else 0,
            "orig_range_bits_mean": round(
                sum(r.orig_range_bits for r in rows) / len(rows), 1
            ) if rows else 0,
            "sub_product_bits_mean": round(
                sum(r.sub_product_bits for r in rows) / len(rows), 1
            ) if rows else 0,
            "sub_c0_counts": c0_counts,
        }
    return summary


def recursion_tree(rem: int, *, maxdepth: int = 6, depth: int = 0) -> dict:
    """Small tree for one remainder: one decompose_remainder step per node."""
    if rem <= 3 or depth >= maxdepth:
        return {"rem": rem, "bits": rem.bit_length(), "leaf": True}
    r0, c0, eps = decompose_remainder(rem)
    return {
        "rem": rem,
        "bits": rem.bit_length(),
        "leaf": False,
        "r0": r0,
        "c0": c0,
        "eps": eps,
        "children": [
            recursion_tree(r0, maxdepth=maxdepth, depth=depth + 1),
            recursion_tree(eps, maxdepth=maxdepth, depth=depth + 1),
        ],
    }


def render_md(
    summary: dict,
    example_steps: list[RemainderStep],
    example_tree: dict,
    puzzle_n: int | None,
) -> str:
    lines = [
        "# C-Theory undecomposed remainder levels",
        "",
        "After the standard cubic tower, each level leaves a **remainder coordinate** "
        "that the hunt pipeline treats as opaque. This report maps those coordinates "
        "and applies one `decompose_remainder()` step to each.",
        "",
        "## Standard tower vs undecomposed remainders",
        "",
        "```",
        "k  = R₁³ + C₁·R₁² + D₁          ← D₁ undecomposed (Phase 3 kangaroo)",
        "R₁ = R₂³ + C₂·R₂² + Δ₂          ← Δ₂ undecomposed (Phase 2 search)",
        "R₂ = S₃³ + γ₃·S₃² + δ₃          ← δ₃ undecomposed",
        "S₃ = S₄³ + γ₄·S₄² + δ₄          ← δ₄ undecomposed",
        "S₄ = S₅³ + γ₅·S₅² + δ₅          ← δ₅ undecomposed",
        "S₅ = S₆³ + γ₆·S₆² + δ₆          ← δ₆ (extended levels 6–8)",
        "...",
        "```",
        "",
        "The **R/S chain** is fully decomposed by `decompose_full()` / "
        "`decompose_extended()`. Only the **remainder digits** at each level stay "
        "undecomposed until Phase 2/3 search or optional `decompose_remainder()` recursion.",
        "",
        "## Corpus summary (one further decomp step per remainder)",
        "",
        "| Level | Remainder | n | recursable | mean fill (val/R²) | "
        "orig range bits | after 1-step bits | C₀ counts {0,1,2} | grows? |",
        "|-------|-----------|--:|-----------:|-------------------:|"
        "----------------:|------------------:|-------------------:|-------:|",
    ]
    order = [f for _, _, f in REMAINDER_LEVELS if f in summary]
    for field in order:
        s = summary[field]
        c = s["sub_c0_counts"]
        grows_pct = (
            round(100 * s["entropy_grows_after_one_step"] / s["n_keys"], 0)
            if s["n_keys"]
            else 0
        )
        lines.append(
            f"| {s['level']} | {s['symbol']} | {s['n_keys']} | {s['recursable']} | "
            f"{s['fill_ratio_mean']:.3f} | {s['orig_range_bits_mean']} | "
            f"{s['sub_product_bits_mean']} | {{{c[0]},{c[1]},{c[2]}}} | "
            f"{grows_pct:.0f}% |"
        )

    lines += [
        "",
        "**Fill ratio** = remainder ÷ parent R² (how far into the Phase 2/3 interval "
        "the true value sits). **Grows?** = fraction of keys where one "
        "`decompose_remainder` step *increases* the product of sub-range sizes "
        "(entropy conservation — almost always yes for hunt-sized remainders).",
        "",
    ]

    if puzzle_n is not None and example_steps:
        lines += [
            f"## Example: puzzle #{puzzle_n}",
            "",
            "| Level | Value (hex) | bits | parent R | fill | → R₀ | C₀ | ε | "
            "1-step product bits |",
            "|-------|-------------|-----:|---------:|-----:|-----:|---:|---:|"
            "--------------------:|",
        ]
        for s in example_steps:
            hx = f"0x{s.value:X}" if s.value else "0"
            lines.append(
                f"| {s.level} {s.symbol} | `{hx}` | {s.value_bits} | "
                f"{s.parent_r:,} | {s.fill_ratio:.3f} | {s.sub_r0:,} | "
                f"{s.sub_c0} | {s.sub_eps:,} | {s.sub_product_bits} |"
            )
        lines += [
            "",
            f"### Recursion tree on D₁ (#{puzzle_n}, depth ≤ 6)",
            "",
            "Each node: `rem = R₀³ + C₀·R₀² + ε` → children on R₀ and ε.",
            "",
            "```json",
            json.dumps(example_tree, indent=2),
            "```",
            "",
        ]

    lines += [
        "## Verdict: further decomp steps",
        "",
        "| Remainder | Hunt phase | Further `decompose_remainder`? | Narrows search? |",
        "|-----------|------------|-------------------------------:|----------------:|",
        "| D₁ | Phase 3 kangaroo | Yes — always bijective | **No** — product range ≥ R₁² |",
        "| Δ₂ | Phase 2 scan | Yes | **No** — product range ≥ R₂² |",
        "| δ₃…δ₈ | Anchor bands only | Yes (usually tiny) | **No** — bands already fixed by γ |",
        "",
        "Optional recursion reorganizes the same entropy into more coordinates "
        "(see `analyze_deeper_decomposition_limits.py`). It never reduces the "
        "Pollard kangaroo budget at Phase 3 because you must still search every "
        "sub-coordinate whose ranges multiply back to the original interval.",
        "",
        "Reproduce: `python3 analyze_undecomposed_levels.py`",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--puzzle", type=int, default=135, help="Example puzzle for detail section")
    ap.add_argument("-o", type=Path, default=Path("output/undecomposed_levels.md"))
    ap.add_argument("--json", type=Path, default=Path("output/undecomposed_levels.json"))
    args = ap.parse_args(argv)

    summary = corpus_summary()
    example_steps: list[RemainderStep] = []
    example_tree: dict = {}
    puz = next((p for p in load_puzzles() if p.number == args.puzzle), None)
    if puz:
        k = key_of(puz.number, puz.private_key)
        if k is not None:
            example_steps = steps_for_key(k)
            d = decompose_full(k)
            example_tree = recursion_tree(d.d1)

    payload = {
        "corpus_summary": summary,
        "example_puzzle": args.puzzle,
        "example_steps": [asdict(s) for s in example_steps],
        "example_d1_tree": example_tree,
    }
    report = render_md(summary, example_steps, example_tree, args.puzzle)

    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(report)
    args.json.write_text(json.dumps(payload, indent=2) + "\n")
    print(report)
    print(f"Wrote {args.o} and {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
