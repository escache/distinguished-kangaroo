#!/usr/bin/env python3
"""
Falsification audit of the "C-Theory pinpoints puzzle #71" claim.

The claim under test (as circulated in chat transcripts):

  1. FUSED R2(71) = 229.9 -> R2 = 230, C2 = 1, D2 = 24968, R1 = 12244868,
     C1 = 0, D1 = 48879394302000, central key k = 0x638702fccbccba9070.
  2. The +/-1 sigma band around that key holds ~0.76% of the puzzle space.
  3. The C-Theory search space for #71 is R1 x R2 ~ 2.8e9 candidates,
     i.e. "a 31-bit space, brute-forceable on a GPU in under a minute".

Claim 1 is reproducible from this repo's code. Claims 2 and 3 are false.
This script proves that with exact counting plus a backtest on solved keys:

  * k = R1^3 + C1*R1^2 + D1 is a bijective re-encoding of k, so conditioning on
    R2 partitions the range instead of shrinking it. Exact count: even a
    *correct* R2 leaves ~2^66 keys, and the +/-1% R2 window covers ~29% of
    [2^70, 2^71).
  * D2/R2^2 and D1/R1^2 are empirically uniform on [0,1) across solved keys, so
    the "central key" is a draw from a flat distribution: it carries no
    localisation power, and the sigma bands are not confidence intervals.

Run: .venv/bin/python research/ctheory/audit_puzzle71_prediction.py
"""

from __future__ import annotations

import argparse
import json
import math
import statistics
from dataclasses import dataclass
from pathlib import Path

from kangaroo_solver.ctheory import (
    decompose_full,
    fused_r2,
    r2_search_window,
)
from kangaroo_solver.puzzle_db import load_puzzles

PUZZLE = 71
LO = 1 << (PUZZLE - 1)
HI = (1 << PUZZLE) - 1
RANGE_WIDTH = HI - LO + 1

# The transcript's own numbers for #71.
CLAIMED_K = 0x638702FCCBCCBA9070
CLAIMED_D2_RATIO = 24968 / 230**2  # 0.472
CLAIMED_D1_RATIO = 48879394302000 / 12244868**2  # 0.326
CLAIMED_CANDIDATES = 12244868 * 230  # "2.8e9, 31-bit space"

# Throughput of a high-end GPU doing scalar mult + HASH160, keys/second.
GPU_KEYS_PER_SEC = 1e8


@dataclass(frozen=True)
class SolvedRow:
    n: int
    r2: int
    c2: int
    d2_ratio: float
    r1: int
    c1: int
    d1_ratio: float
    k: int


def solved_rows(min_n: int = 67) -> list[SolvedRow]:
    rows: list[SolvedRow] = []
    for p in load_puzzles():
        if not p.private_key or p.number < min_n:
            continue
        k = int(p.private_key, 16)
        d = decompose_full(k)
        rows.append(
            SolvedRow(
                n=p.number,
                r2=d.r2,
                c2=d.c2,
                d2_ratio=d.delta2 / d.r2**2,
                r1=d.r1,
                c1=d.c1,
                d1_ratio=d.d1 / d.r1**2,
                k=k,
            )
        )
    return sorted(rows, key=lambda r: r.n)


def keys_with_r2(r2: int, lo: int = LO, hi: int = HI) -> int:
    """Exact number of k in [lo, hi] whose level-2 decomposition yields this R2.

    R2 = floor(R1^(1/3)) and R1 = floor(k^(1/3)), so the R2 class is the closed
    interval k in [(R2^3)^3, ((R2+1)^3)^3 - 1] — the (C2, D2) and (C1, D1)
    coordinates only re-index inside it.
    """
    a = max(lo, (r2**3) ** 3)
    b = min(hi, ((r2 + 1) ** 3) ** 3 - 1)
    return b - a + 1 if b >= a else 0


def predicted_central_key(n: int, *, r2: int | None = None) -> int:
    """Rebuild the transcript's 'central key' recipe for any N.

    R2 from FUSED (or the supplied oracle value), C2 = 1, and the mean-ratio
    fills D2 = 0.472*R2^2, C1 = 0, D1 = 0.326*R1^2.
    """
    r2_val = r2 if r2 is not None else round(fused_r2(n))
    d2 = int(CLAIMED_D2_RATIO * r2_val**2)
    r1 = r2_val**3 + 1 * r2_val**2 + d2
    d1 = int(CLAIMED_D1_RATIO * r1**2)
    return r1**3 + 0 * r1**2 + d1


def bits(x: float) -> float:
    return math.log2(x) if x > 0 else 0.0


def build_report() -> tuple[str, dict]:
    rows = solved_rows()
    fused = fused_r2(PUZZLE)
    _, r2_lo, r2_hi = r2_search_window(PUZZLE)

    exact_r2_keys = keys_with_r2(round(fused))
    window_keys = sum(keys_with_r2(r2) for r2 in range(r2_lo, r2_hi + 1))

    d2_ratios = [r.d2_ratio for r in rows]
    d1_ratios = [r.d1_ratio for r in rows]

    # Backtest the central-key recipe on solved puzzles.
    backtest = []
    for r in rows:
        pred_fused = predicted_central_key(r.n)
        pred_oracle = predicted_central_key(r.n, r2=r.r2)
        width = (1 << r.n) - (1 << (r.n - 1))
        backtest.append(
            {
                "n": r.n,
                "err_bits_fused_r2": bits(abs(pred_fused - r.k)),
                "err_bits_oracle_r2": bits(abs(pred_oracle - r.k)),
                "range_bits": bits(width),
                "err_frac_of_range_oracle_r2": abs(pred_oracle - r.k) / width,
            }
        )
    median_oracle_frac = statistics.median(
        b["err_frac_of_range_oracle_r2"] for b in backtest
    )
    # Same recipe applied to #71 itself: how far off would we expect to be?
    expected_miss_71 = median_oracle_frac * RANGE_WIDTH

    gpu_years_exact = exact_r2_keys / GPU_KEYS_PER_SEC / (365 * 86400)
    gpu_years_claim = CLAIMED_CANDIDATES / GPU_KEYS_PER_SEC / (365 * 86400)

    payload = {
        "puzzle": PUZZLE,
        "fused_r2": fused,
        "r2_window": [r2_lo, r2_hi],
        "claimed_central_key": hex(CLAIMED_K),
        "claimed_candidates": CLAIMED_CANDIDATES,
        "keys_with_exact_r2": exact_r2_keys,
        "keys_in_r2_window": window_keys,
        "r2_window_fraction_of_range": window_keys / RANGE_WIDTH,
        "d2_ratio_mean": statistics.mean(d2_ratios),
        "d1_ratio_mean": statistics.mean(d1_ratios),
        "d1_ratio_stdev": statistics.stdev(d1_ratios),
        "median_err_fraction_oracle_r2": median_oracle_frac,
        "expected_miss_keys_puzzle71": expected_miss_71,
        "gpu_years_exact_r2": gpu_years_exact,
        "backtest": backtest,
    }

    d = decompose_full(CLAIMED_K)
    lines = [
        "# Audit — \"C-Theory pinpoints puzzle #71\"",
        "",
        f"Range `[2^70, 2^71)` = {RANGE_WIDTH:,} keys. No on-chain pubkey, so every",
        "candidate costs a scalar multiplication plus HASH160.",
        "",
        "## 1. Reproducible parts (the arithmetic checks out)",
        "",
        f"- `fused_r2(71)` = **{fused:.4f}**, window (+/-1%) = **[{r2_lo}, {r2_hi}]**.",
        f"- `{CLAIMED_K:#x}` decomposes to R2={d.r2}, C2={d.c2}, D2={d.delta2}, "
        f"R1={d.r1}, C1={d.c1}, D1={d.d1} — matching the transcript exactly.",
        "- So the *encoding* is right. What follows is what it does not buy you.",
        "",
        "## 2. The decomposition is a bijection, not a reduction",
        "",
        "`k = R1^3 + C1*R1^2 + D1` with `R1 = floor(k^(1/3))` and `D1 < R1^2` is a",
        "change of coordinates. Conditioning on R2 partitions the range; it does not",
        "shrink it. Exact counts over `[2^70, 2^71)`:",
        "",
        "| Conditioning | Keys remaining | log2 | Fraction of range |",
        "|---|---|---|---|",
        f"| R2 exactly {round(fused)} (oracle) | {exact_r2_keys:,} | "
        f"{bits(exact_r2_keys):.2f} | {exact_r2_keys / RANGE_WIDTH:.3f} |",
        f"| R2 in [{r2_lo}, {r2_hi}] | {window_keys:,} | {bits(window_keys):.2f} | "
        f"{window_keys / RANGE_WIDTH:.3f} |",
        f"| nothing | {RANGE_WIDTH:,} | {bits(RANGE_WIDTH):.2f} | 1.000 |",
        "",
        f"A *perfect* R2 oracle is worth {bits(RANGE_WIDTH) - bits(exact_r2_keys):.1f} bits.",
        f"The claimed `R1 x R2 = {CLAIMED_CANDIDATES:,}` (2^{bits(CLAIMED_CANDIDATES):.1f})",
        f"understates the real conditioned space by ~2^{bits(exact_r2_keys) - bits(CLAIMED_CANDIDATES):.0f}.",
        f"At {GPU_KEYS_PER_SEC:.0e} keys/s that is {gpu_years_exact:,.0f} GPU-years, not the",
        f"{gpu_years_claim * 365 * 86400:.0f} seconds the transcript predicts.",
        "",
        "## 3. The remainders carry no predictive signal",
        "",
        f"Across {len(rows)} solved puzzles with N >= 67:",
        "",
        f"- `D2/R2^2`: mean {statistics.mean(d2_ratios):.3f}, "
        f"stdev {statistics.stdev(d2_ratios):.3f}, "
        f"min {min(d2_ratios):.3f}, max {max(d2_ratios):.3f}",
        f"- `D1/R1^2`: mean {statistics.mean(d1_ratios):.3f}, "
        f"stdev {statistics.stdev(d1_ratios):.3f}, "
        f"min {min(d1_ratios):.3f}, max {max(d1_ratios):.3f}",
        "",
        "Both are consistent with uniform on [0,1) (uniform mean 0.5, stdev 0.289) and",
        "show no trend in N. Plugging the mean ratio in is therefore a guess at the",
        "midpoint of a flat distribution, and the \"+/-1 sigma / 2 sigma\" bands are not",
        "confidence intervals over the key.",
        "",
        "## 4. Backtest of the central-key recipe on solved keys",
        "",
        "Same recipe (mean-ratio fills), applied to puzzles whose answer we know:",
        "",
        "| N | err bits (FUSED R2) | err bits (oracle R2) | range bits | err / range (oracle) |",
        "|---|---|---|---|---|",
    ]
    for b in backtest:
        lines.append(
            f"| {b['n']} | {b['err_bits_fused_r2']:.1f} | {b['err_bits_oracle_r2']:.1f} | "
            f"{b['range_bits']:.0f} | {b['err_frac_of_range_oracle_r2']:.3f} |"
        )
    lines += [
        "",
        f"Median miss with a *perfect* R2 oracle is {median_oracle_frac:.1%} of the range.",
        f"Scaled to #71 that is ~{expected_miss_71:.2e} keys (2^{bits(expected_miss_71):.0f}) between",
        f"the 'central key' and the answer — ~{expected_miss_71 / GPU_KEYS_PER_SEC / (365 * 86400):,.0f}",
        "GPU-years of sweeping just to cover the expected offset. The point prediction",
        "is not actionable at any band width.",
        "",
        "## 5. What is actually true for #71",
        "",
        "- No pubkey means no kangaroo, no BSGS, no rho: every method needs the point.",
        "- The honest cost is ~2^70 address checks, matching",
        "  `research/ctheory/analyze_ctheory_puzzle71.py`, whose report already says so.",
        "- C-Theory's usable role on #71 is slot *ordering* (Tier II), not space",
        "  reduction. A 2^31 candidate count is ~2^35 short of the R2-conditioned",
        "  space and ~2^39 short of the honest 2^70 total.",
        "",
    ]
    return "\n".join(lines), payload


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-o", "--output", type=Path, default=Path("output/audit_puzzle71_prediction.md"))
    args = ap.parse_args()

    report, payload = build_report()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report)
    args.output.with_suffix(".json").write_text(json.dumps(payload, indent=2))
    print(report)
    print(f"Wrote {args.output} and {args.output.with_suffix('.json')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
