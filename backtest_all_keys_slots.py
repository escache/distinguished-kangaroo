#!/usr/bin/env python3
"""
Per-key slot backtest across ALL known keys.

For every solved puzzle key this dumps the full C-Theory slot decomposition
(R2, C2, Δ2, C1, D1 and the level-3 anchors) plus the *honest* leave-one-out
question: pretending we only know N and the pubkey, where does each true
component land, when the calibration data EXCLUDES the held-out key?

The existing ``backtest_hunt_pipeline.py`` reports an in-sample number: the
Δ2 ratio hint list is loaded from all solved keys, so each key trivially finds
its own ratio. This tool separates:

  * in-sample  — ratio list includes the held-out key (leaky, optimistic)
  * LOO        — ratio list rebuilt without the held-out key (honest)

  python3 backtest_all_keys_slots.py
  python3 backtest_all_keys_slots.py --min-n 105 -o output/all_keys_slot_backtest.md
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import asdict, dataclass
from decimal import Decimal, getcontext
from pathlib import Path

from kangaroo_solver.ctheory import decompose_full, fused_r2
from kangaroo_solver.phase2 import feasible_delta2_interval
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles
from kangaroo_solver.research import (
    enumerate_feasible_r2_lattice,
    rank_feasible_r2_by_fused,
)

K135 = 0x6D9392A16883F90903D5F78DA57AF07EB2


def key_of(p) -> int | None:
    if p.number == 135:
        return K135
    return int(p.private_key, 16) if p.private_key else None


def high_n_ratios_excluding(held_out_n: int, *, lo: int = 105, hi: int = 135) -> list[float]:
    """Δ2/R2² ratios from solved keys in [lo, hi], excluding held_out_n (LOO)."""
    getcontext().prec = 50
    ratios: list[float] = []
    for p in sorted(load_puzzles(), key=lambda x: x.number):
        if p.number < lo or p.number > hi or p.number == held_out_n:
            continue
        k = key_of(p)
        if k is None:
            continue
        d = decompose_full(k)
        lim = d.r2 * d.r2
        if lim:
            ratios.append(d.delta2 / lim)
    return ratios


@dataclass
class KeySlot:
    n: int
    # full decomposition (the "slot")
    r1: int
    c1: int
    d1: int
    r2: int
    c2: int
    delta2: int
    s3: int
    g3: int
    delta3: int
    # normalized positions (the "slot data" to compare across keys)
    u_key: float           # (k-lo)/width in [0,1)
    r2_frac_in_lattice: float   # position of R2 within feasible lattice
    r2_fused_rank_pct: float    # rank when ordered by |R2-FUSED|
    delta2_ratio: float         # Δ2/R2²
    delta2_pos_in_feasible: float  # position within feasible Δ2 interval
    delta2_feasible_bits: float
    d1_ratio: float             # D1/R1²
    # honest LOO predictability
    loo_delta2_nearest_ratio_err: float   # |own ratio - nearest LOO neighbor ratio|
    loo_delta2_abs_err_frac: float        # that error × R2² ÷ feasible width


def build_key_slot(n: int) -> KeySlot | None:
    p = get_puzzle(n)
    if not p:
        return None
    k = key_of(p)
    if k is None:
        return None
    d = decompose_full(k)
    lo, hi = p.range_min, p.range_max
    width = hi - lo + 1
    u = (k - lo) / width

    lattice = enumerate_feasible_r2_lattice(n)
    lat_sorted = sorted(lattice)
    r2_frac = (lat_sorted.index(d.r2) / len(lat_sorted)) if d.r2 in lattice else float("nan")
    ranked = rank_feasible_r2_by_fused(n)
    rank = next((r["rank"] for r in ranked if r["r2"] == d.r2), None)
    rank_pct = (100 * rank / len(ranked)) if rank else float("nan")

    r2sq = d.r2 * d.r2
    d2_ratio = d.delta2 / r2sq if r2sq else float("nan")
    iv = feasible_delta2_interval(d.r2, d.c2, lo, hi)
    if iv:
        fw = iv[1] - iv[0] + 1
        d2_pos = (d.delta2 - iv[0]) / fw if fw else float("nan")
        fw_bits = math.log2(fw) if fw > 0 else 0.0
    else:
        fw = 0
        d2_pos = float("nan")
        fw_bits = 0.0
    d1_ratio = d.d1 / (d.r1 * d.r1) if d.r1 else float("nan")

    # LOO Δ2: nearest calibration-neighbor ratio (excluding this key)
    loo_err = float("nan")
    loo_abs_frac = float("nan")
    if n >= 105:
        neigh = high_n_ratios_excluding(n)
        if neigh:
            nearest = min(neigh, key=lambda r: abs(r - d2_ratio))
            loo_err = abs(d2_ratio - nearest)
            if fw:
                loo_abs_frac = loo_err * r2sq / fw

    return KeySlot(
        n=n,
        r1=d.r1,
        c1=d.c1,
        d1=d.d1,
        r2=d.r2,
        c2=d.c2,
        delta2=d.delta2,
        s3=d.s3,
        g3=d.g3,
        delta3=d.delta3,
        u_key=round(u, 6),
        r2_frac_in_lattice=round(r2_frac, 4),
        r2_fused_rank_pct=round(rank_pct, 2),
        delta2_ratio=round(d2_ratio, 6),
        delta2_pos_in_feasible=round(d2_pos, 4),
        delta2_feasible_bits=round(fw_bits, 2),
        d1_ratio=round(d1_ratio, 6),
        loo_delta2_nearest_ratio_err=round(loo_err, 6),
        loo_delta2_abs_err_frac=round(loo_abs_frac, 4),
    )


def _mean(xs: list[float]) -> float:
    xs = [x for x in xs if x == x]
    return sum(xs) / len(xs) if xs else float("nan")


def render_md(slots: list[KeySlot], *, min_n: int) -> str:
    high = [s for s in slots if s.n >= 105]

    lines = [
        "# Per-key slot backtest — all known keys",
        "",
        f"Keys: **{len(slots)}** (N≥{min_n}). High-N focus: **{len(high)}** keys (N≥105).",
        "",
        "Each row is the true **slot** for a solved key: the exact "
        "`(R2, C2, Δ2, C1, D1)` plus the anchors `(S3, γ3, δ3)`. The `frac`/`pos`/"
        "`ratio` columns are the *normalized slot data* we compare across keys to look "
        "for a predictable pattern.",
        "",
        "## Full slot table (N≥105)",
        "",
        "| N | R2 | C2 | Δ2 | C1 | S3 | γ3 | δ3 | D1/R1² |",
        "|---|----|----|----|----|----|----|----|--------|",
    ]
    for s in high:
        lines.append(
            f"| {s.n} | {s.r2:,} | {s.c2} | {s.delta2:,} | {s.c1} | "
            f"{s.s3} | {s.g3} | {s.delta3} | {s.d1_ratio:.4f} |"
        )

    lines += [
        "",
        "## Normalized slot data (is any of it predictable?)",
        "",
        "| N | u_key | R2 lattice-frac | R2 FUSED rank% | Δ2/R2² | Δ2 pos-in-feasible | Δ2 feas bits |",
        "|---|-------|-----------------|----------------|--------|--------------------|--------------|",
    ]
    for s in high:
        lines.append(
            f"| {s.n} | {s.u_key:.3f} | {s.r2_frac_in_lattice:.3f} | "
            f"{s.r2_fused_rank_pct:.1f}% | {s.delta2_ratio:.4f} | "
            f"{s.delta2_pos_in_feasible:.3f} | {s.delta2_feasible_bits:.1f} |"
        )

    lines += [
        "",
        "## Honest leave-one-out (LOO) — hold out each key's own data",
        "",
        "For Δ2 we rebuild the ratio hint list **without** the held-out key, then take the "
        "**oracle-nearest** surviving neighbor ratio (best case — blind you do not know which "
        "of the 6 neighbors is closest). `abs_err_frac` = distance from the true Δ2 to that "
        "nearest neighbor's predicted point, as a fraction of the feasible Δ2 interval. "
        "Even 9% of a 2^30 interval is ~2^26 values — a kangaroo slot needs a *point*, so this "
        "is not a usable point predictor.",
        "",
        "| N | own Δ2/R2² | nearest LOO neighbor err | remaining Δ2 scan (frac of feasible) |",
        "|---|------------|--------------------------|--------------------------------------|",
    ]
    for s in high:
        lines.append(
            f"| {s.n} | {s.delta2_ratio:.4f} | {s.loo_delta2_nearest_ratio_err:.4f} | "
            f"{s.loo_delta2_abs_err_frac:.3f} |"
        )

    # Aggregate honesty metrics
    r2_rank = _mean([s.r2_fused_rank_pct for s in high])
    d2_pos = [s.delta2_pos_in_feasible for s in high]
    d1r = [s.d1_ratio for s in high]
    loo_frac = _mean([s.loo_delta2_abs_err_frac for s in high])

    lines += [
        "",
        "## Verdict — what the slot data shows",
        "",
        f"- **R2 (FUSED ordering):** mean true-R2 rank = **{r2_rank:.1f}%** of the lattice. "
        "50% = worthless ordering. No trend with N.",
        f"- **Δ2 position in feasible interval:** {', '.join(f'{x:.2f}' for x in d2_pos)} "
        "— scattered across [0,1], no pattern.",
        f"- **D1/R1² ratio:** {', '.join(f'{x:.2f}' for x in d1r)} "
        "— the calibration band `high_n_minmax` spans this, but only as a width cut, not a point predictor.",
        f"- **Δ2 blind (LOO):** even the oracle-nearest held-out neighbor is off by "
        f"**{loo_frac*100:.0f}%** of the feasible Δ2 interval on average "
        "(~2^26 values at N≥135) — and blind you cannot pick that neighbor. "
        "The in-sample '100% top-16' from the old pipeline is pure leakage: the 7-entry "
        "ratio list contains each key's own ratio.",
        "",
        "### Bottom line",
        "",
        "Every normalized slot coordinate (R2 rank, Δ2 position, C1, C2, γ3) is consistent "
        "with the key being uniform-random in its range. The decomposition **organizes** the "
        "search (removes infeasible regions) but does not make any coordinate **predictable** "
        "out-of-sample. The only honest reductions are structural: feasible R2 lattice, "
        "C2=0 at N≥130, and the ~54% D1 width band — all already in the pipeline.",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--min-n", type=int, default=67)
    ap.add_argument("-o", type=Path, default=Path("output/all_keys_slot_backtest.md"))
    ap.add_argument("--json", type=Path, default=Path("output/all_keys_slot_backtest.json"))
    args = ap.parse_args()

    slots: list[KeySlot] = []
    for p in sorted(load_puzzles(), key=lambda x: x.number):
        if p.number < args.min_n:
            continue
        if key_of(p) is None:
            continue
        s = build_key_slot(p.number)
        if s:
            slots.append(s)

    report = render_md(slots, min_n=args.min_n)
    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(report)
    args.json.write_text(json.dumps([asdict(s) for s in slots], indent=2))

    print(report)
    print(f"Wrote {args.o} and {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
