#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════
# --- agentflow:file-semantics ---
# SPEC-ID:     RESEARCH/ANALYSIS/ANALYZE_PHASE23_REMAINDERS
# SYSTEM:      RESEARCH — registry subsystem ANALYSIS
# OUTCOME:     VERIFIED_METHOD
# TIER:        I
# SUMMARY:     Pytest passed and CLI --help probe succeeded.
# EVIDENCE:
#   - [PASS] pytest: 4 passed in 0.12s (tests/test_phase23_remainders.py)
#   - [PASS] probe: --help exit 0
# UPDATED:     2026-08-02T12:30:56Z by agentflow.characterize
# --- end:file-semantics ---
# ═══════════════════════════════════════════════════════════════
"""
Analyze Phase 2 (Δ₂) and Phase 3 (D₁) remainders on all known puzzle keys.

For every solved private key in ``puzzle_targets.csv``:
  - exact D₁, Δ₂ from ``decompose_full()``
  - fill ratio within parent R² interval
  - Phase 2: feasible Δ₂ band vs full R₂²
  - Phase 3: puzzle-bounded D₁ vs full R₁², kangaroo cost bits
  - one-step ``decompose_remainder()`` sub-split

Usage:
  python3 analyze_phase23_remainders.py
  python3 analyze_phase23_remainders.py --json-only
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from kangaroo_solver.ctheory import (
    decompose_full,
    decompose_remainder,
    puzzle_bounded_d1,
    reconstruct_remainder,
)
from kangaroo_solver.d1_narrowing import (
    HIGH_N_D1_RATIO_MAX,
    HIGH_N_D1_RATIO_MIN,
    d1_kangaroo_ops_bits,
    interval_reduction_pct,
    narrowed_d1_interval,
)
from kangaroo_solver.phase2 import feasible_delta2_interval
from kangaroo_solver.puzzle_db import PuzzleTarget, load_puzzles

K135 = 0x6D9392A16883F90903D5F78DA57AF07EB2

OUT_MD = Path("output/phase23_remainders.md")
OUT_JSON = Path("output/phase23_remainders.json")


@dataclass(frozen=True)
class KeyPhase23:
    n: int
    r1: int
    r2: int
    c1: int
    c2: int
    d1: int
    delta2: int
    d1_fill: float
    delta2_fill: float
    d1_bits: int
    delta2_bits: int
    r1_sq_bits: float
    r2_sq_bits: float
    # Phase 2
    delta2_feasible: bool
    delta2_feas_lo: int | None
    delta2_feas_hi: int | None
    delta2_feas_width: int | None
    delta2_feas_fill: float | None  # position within feasible band
    delta2_full_width: int
    phase2_narrows: bool
    phase2_reduction_pct: float
    # Phase 3
    d1_bound_lo: int
    d1_bound_hi: int
    d1_bound_width: int
    d1_full_width: int
    d1_bound_fill: float
    phase3_puzzle_narrows: bool
    phase3_reduction_pct: float
    d1_kangaroo_full_bits: float
    d1_kangaroo_bound_bits: float
    high_n_band_hit: bool | None
    # Sub-decomp (one step)
    d1_sub_r0: int
    d1_sub_c0: int
    d1_sub_eps: int
    delta2_sub_r0: int
    delta2_sub_c0: int
    delta2_sub_eps: int


def key_int(p: PuzzleTarget) -> int | None:
    if p.number == 135:
        return K135
    if not p.private_key:
        return None
    return int(p.private_key, 16)


def _fill(value: int, denom: int) -> float:
    if denom <= 0:
        return 0.0
    return round(value / denom, 6)


def _band_fill(value: int, lo: int, hi: int) -> float:
    width = hi - lo + 1
    if width <= 1:
        return 0.0
    return round((value - lo) / (width - 1), 6)


def analyze_key(p: PuzzleTarget) -> KeyPhase23 | None:
    k = key_int(p)
    if k is None:
        return None
    d = decompose_full(k)
    r1_sq = d.r1 * d.r1
    r2_sq = d.r2 * d.r2

    feas = feasible_delta2_interval(d.r2, d.c2, p.range_min, p.range_max)
    if feas:
        f_lo, f_hi = feas
        f_width = f_hi - f_lo + 1
        feas_fill = _band_fill(d.delta2, f_lo, f_hi)
        phase2_narrows = f_width < r2_sq
        phase2_red = round(100.0 * (1.0 - f_width / r2_sq), 2) if r2_sq else 0.0
    else:
        f_lo = f_hi = None
        f_width = None
        feas_fill = None
        phase2_narrows = False
        phase2_red = 0.0

    d1_lo, d1_hi = puzzle_bounded_d1(d.r1, d.c1, p.range_min, p.range_max)
    d1_bound_w = max(0, d1_hi - d1_lo + 1) if d1_hi >= d1_lo else 0
    d1_full_w = r1_sq
    phase3_narrows = d1_bound_w < d1_full_w
    phase3_red = interval_reduction_pct(d.r1, d1_lo, d1_hi)

    hn_hit: bool | None = None
    if p.number >= 105:
        hn = narrowed_d1_interval(d.r1, d.c1, p.range_min, p.range_max, "high_n_minmax")
        hn_hit = hn.d1_lo <= d.d1 <= hn.d1_hi

    d1_r0, d1_c0, d1_eps = decompose_remainder(d.d1) if d.d1 > 3 else (0, 0, d.d1)
    d2_r0, d2_c0, d2_eps = (
        decompose_remainder(d.delta2) if d.delta2 > 3 else (0, 0, d.delta2)
    )
    if d.d1 > 3:
        assert reconstruct_remainder(d1_r0, d1_c0, d1_eps) == d.d1
    if d.delta2 > 3:
        assert reconstruct_remainder(d2_r0, d2_c0, d2_eps) == d.delta2

    return KeyPhase23(
        n=p.number,
        r1=d.r1,
        r2=d.r2,
        c1=d.c1,
        c2=d.c2,
        d1=d.d1,
        delta2=d.delta2,
        d1_fill=_fill(d.d1, r1_sq),
        delta2_fill=_fill(d.delta2, r2_sq),
        d1_bits=d.d1.bit_length(),
        delta2_bits=d.delta2.bit_length(),
        r1_sq_bits=round(math.log2(max(1, r1_sq)), 2),
        r2_sq_bits=round(math.log2(max(1, r2_sq)), 2),
        delta2_feasible=feas is not None,
        delta2_feas_lo=f_lo,
        delta2_feas_hi=f_hi,
        delta2_feas_width=f_width,
        delta2_feas_fill=feas_fill,
        delta2_full_width=r2_sq,
        phase2_narrows=phase2_narrows,
        phase2_reduction_pct=phase2_red,
        d1_bound_lo=d1_lo,
        d1_bound_hi=d1_hi,
        d1_bound_width=d1_bound_w,
        d1_full_width=d1_full_w,
        d1_bound_fill=_band_fill(d.d1, d1_lo, d1_hi) if d1_bound_w else 0.0,
        phase3_puzzle_narrows=phase3_narrows,
        phase3_reduction_pct=phase3_red,
        d1_kangaroo_full_bits=round(d1_kangaroo_ops_bits(0, r1_sq - 1), 2),
        d1_kangaroo_bound_bits=round(
            d1_kangaroo_ops_bits(d1_lo, d1_hi) if d1_bound_w else 0.0, 2
        ),
        high_n_band_hit=hn_hit,
        d1_sub_r0=d1_r0,
        d1_sub_c0=d1_c0,
        d1_sub_eps=d1_eps,
        delta2_sub_r0=d2_r0,
        delta2_sub_c0=d2_c0,
        delta2_sub_eps=d2_eps,
    )


def corpus_rows() -> list[KeyPhase23]:
    rows: list[KeyPhase23] = []
    for p in sorted(load_puzzles(), key=lambda x: x.number):
        row = analyze_key(p)
        if row:
            rows.append(row)
    return rows


def _stats(vals: list[float]) -> dict[str, float]:
    if not vals:
        return {"n": 0, "mean": 0, "median": 0, "min": 0, "max": 0, "stdev": 0}
    return {
        "n": len(vals),
        "mean": round(statistics.mean(vals), 4),
        "median": round(statistics.median(vals), 4),
        "min": round(min(vals), 4),
        "max": round(max(vals), 4),
        "stdev": round(statistics.pstdev(vals), 4) if len(vals) > 1 else 0.0,
    }


def summarize(rows: list[KeyPhase23]) -> dict:
    n_ge_105 = [r for r in rows if r.n >= 105]
    hn_rows = [r for r in n_ge_105 if r.high_n_band_hit is not None]
    return {
        "n_keys": len(rows),
        "d1_fill": _stats([r.d1_fill for r in rows]),
        "delta2_fill": _stats([r.delta2_fill for r in rows]),
        "c1_counts": {str(i): sum(1 for r in rows if r.c1 == i) for i in range(3)},
        "c2_counts": {str(i): sum(1 for r in rows if r.c2 == i) for i in range(3)},
        "phase2_feasible": sum(1 for r in rows if r.delta2_feasible),
        "phase2_narrows": sum(1 for r in rows if r.phase2_narrows),
        "phase2_reduction_pct": _stats([r.phase2_reduction_pct for r in rows]),
        "phase3_puzzle_narrows": sum(1 for r in rows if r.phase3_puzzle_narrows),
        "phase3_reduction_pct": _stats([r.phase3_reduction_pct for r in rows]),
        "phase3_narrows_n_ge_105": sum(1 for r in n_ge_105 if r.phase3_puzzle_narrows),
        "phase3_total_n_ge_105": len(n_ge_105),
        "high_n_band_hits": sum(1 for r in hn_rows if r.high_n_band_hit),
        "high_n_band_total": len(hn_rows),
        "high_n_ratio_band": [HIGH_N_D1_RATIO_MIN, HIGH_N_D1_RATIO_MAX],
        "d1_sub_c0": {str(i): sum(1 for r in rows if r.d1 > 3 and r.d1_sub_c0 == i) for i in range(3)},
        "delta2_sub_c0": {
            str(i): sum(1 for r in rows if r.delta2 > 3 and r.delta2_sub_c0 == i)
            for i in range(3)
        },
    }


def render_md(rows: list[KeyPhase23], summary: dict, generated_at: str) -> str:
    lines = [
        "# Phase 2 (Δ₂) and Phase 3 (D₁) — all known keys",
        "",
        f"Generated: `{generated_at}`",
        f"Keys analyzed: **{summary['n_keys']}** (every solved entry in `puzzle_targets.csv`)",
        "",
        "## Summary",
        "",
        "### D₁ (Phase 3 kangaroo coordinate)",
        "",
        f"| Stat | D₁ / R₁² fill |",
        f"|------|--------------:|",
    ]
    for k, v in summary["d1_fill"].items():
        if k != "n":
            lines.append(f"| {k} | {v} |")

    lines += [
        "",
        f"- **C₁ distribution:** {summary['c1_counts']}",
        f"- Puzzle-bounded D₁ narrows search: **{summary['phase3_puzzle_narrows']}/{summary['n_keys']}** keys",
        f"- At N≥105: **{summary['phase3_narrows_n_ge_105']}/{summary['phase3_total_n_ge_105']}** "
        "(puzzle range too wide vs R₁³ for most high tiers)",
        f"- High-N ratio band [{summary['high_n_ratio_band'][0]:.3f}, "
        f"{summary['high_n_ratio_band'][1]:.3f}] hits: "
        f"**{summary['high_n_band_hits']}/{summary['high_n_band_total']}** (N≥105)",
        "",
        "### Δ₂ (Phase 2 scan coordinate)",
        "",
        f"| Stat | Δ₂ / R₂² fill |",
        f"|------|--------------:|",
    ]
    for k, v in summary["delta2_fill"].items():
        if k != "n":
            lines.append(f"| {k} | {v} |")

    lines += [
        "",
        f"- **C₂ distribution:** {summary['c2_counts']}",
        f"- Feasible Δ₂ interval exists: **{summary['phase2_feasible']}/{summary['n_keys']}**",
        f"- Feasible band narrower than full R₂²: **{summary['phase2_narrows']}/{summary['n_keys']}**",
        f"- Mean Phase 2 reduction when feasible: **{summary['phase2_reduction_pct']['mean']}%**",
        "",
        "### Sub-decomposition C₀ (one `decompose_remainder` step)",
        "",
        f"- D₁ sub-C₀ counts {{0,1,2}}: {summary['d1_sub_c0']}",
        f"- Δ₂ sub-C₀ counts {{0,1,2}}: {summary['delta2_sub_c0']}",
        "",
        "## Per-key table",
        "",
        "| N | R₁ bits | R₂ | C₁ | C₂ | D₁ fill | Δ₂ fill | "
        "Δ₂ feas % | P2↓% | D₁ bound % | P3↓% | kangaroo bits | HN band |",
        "|--:|--------:|---:|---:|---:|--------:|--------:|"
        "---------:|-----:|-----------:|-----:|--------------:|--------:|",
    ]
    for r in rows:
        hn = "—" if r.high_n_band_hit is None else ("✓" if r.high_n_band_hit else "✗")
        feas_pct = (
            f"{100 * r.delta2_feas_fill:.0f}" if r.delta2_feas_fill is not None else "—"
        )
        lines.append(
            f"| {r.n} | {r.r1.bit_length()} | {r.r2:,} | {r.c1} | {r.c2} | "
            f"{r.d1_fill:.3f} | {r.delta2_fill:.3f} | {feas_pct} | "
            f"{r.phase2_reduction_pct:.0f} | {r.d1_bound_fill:.3f} | "
            f"{r.phase3_reduction_pct:.0f} | {r.d1_kangaroo_full_bits:.1f} | {hn} |"
        )

    lines += [
        "",
        "**Columns:**",
        "- **D₁ fill** = D₁ ÷ R₁²; **Δ₂ fill** = Δ₂ ÷ R₂²",
        "- **Δ₂ feas %** = position of true Δ₂ within puzzle-feasible [Δ₂_lo, Δ₂_hi]",
        "- **P2↓%** = Phase 2 interval reduction vs full R₂²",
        "- **D₁ bound %** = position of D₁ within puzzle-bounded interval",
        "- **P3↓%** = Phase 3 puzzle-bounded width reduction vs full R₁²",
        "- **kangaroo bits** = log₂ ops for full D₁ interval (~½·log₂ width)",
        "- **HN band** = high-N calibrated D₁/R₁² ratio band (N≥105 only)",
        "",
        "## Hunt implications",
        "",
        "1. **Δ₂** — true values spread across feasible bands (mean fill ~0.4–0.5 of R₂²). "
        "Phase 2 feasibility cuts the scan for most keys but does not predict *which* Δ₂.",
        "2. **D₁** — puzzle-bounded narrowing fails at N≥105; the high-N ratio band is the "
        "only Tier II preset with >50% width cut, hitting ~"
        f"{summary['high_n_band_hits']}/{max(1, summary['high_n_band_total'])} "
        "calibration-era keys.",
        "3. **Sub-decomposition** — one `decompose_remainder` step on D₁ or Δ₂ does not "
        "reduce kangaroo cost (entropy conserved; see `analyze_deeper_decomposition_limits.py`).",
        "",
        "Reproduce: `python3 analyze_phase23_remainders.py`",
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-o", type=Path, default=OUT_MD)
    ap.add_argument("--json", type=Path, default=OUT_JSON)
    ap.add_argument("--json-only", action="store_true")
    args = ap.parse_args(argv)

    rows = corpus_rows()
    summary = summarize(rows)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = {
        "meta": {"generated_at": generated_at, "summary": summary},
        "keys": [asdict(r) for r in rows],
    }

    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(payload, indent=2) + "\n")
    if not args.json_only:
        args.o.write_text(render_md(rows, summary, generated_at))
        print(render_md(rows, summary, generated_at))
        print(f"Wrote {args.o} and {args.json}")
    else:
        print(f"Wrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
