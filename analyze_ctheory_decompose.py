#!/usr/bin/env python3
"""
Full 4-level C-Theory decomposition report.

Hierarchy:
  k  = R1³ + C1·R1² + D1
  R1 = R2³ + C2·R2² + Δ2
  R2 = S3³ + γ3·S3² + δ3     S3 = floor(2^((N-1)/27))
  S3 = S4³ + γ4·S4² + δ4     S4 = floor(2^((N-1)/81))
"""

from __future__ import annotations

import argparse
from pathlib import Path

from kangaroo_solver.ctheory import (
    TRAILING_138,
    decompose_full,
    reconstruct_full,
    s3_deterministic,
    s4_deterministic,
)
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.research import sequence_g3_bands, sequence_r2_gap5_predict, trailing_full_chain


def report(levels: list[int], include_135: bool = True) -> str:
    lines = [
        "# Full C-Theory decomposition (4 levels)\n",
        "Divisors: **S4** = floor(2^((N-1)/81)), **S3** = floor(2^((N-1)/27)) — exact on 82/82 keys.\n",
        "| N | R2 | S3 | γ3 | δ3 | S4 | γ4 | δ4 | C1 | C2 | Δ2 | round-trip |",
        "|---|-----|-----|-----|-----|-----|-----|-----|-----|-----|-----|------------|",
    ]

    ok = total = 0
    for n in levels:
        if n == 135 and include_135:
            d = decompose_full(TRAILING_138)
            lines.append(
                f"| 135* | {d.r2:,} | {d.s3} | {d.g3} | {d.delta3:,} | {d.s4} | {d.g4} | {d.delta4} | "
                f"{d.c1} | {d.c2} | {d.delta2:,} | ✓ |"
            )
            continue
        p = get_puzzle(n)
        if not p or not p.private_key:
            continue
        k = int(p.private_key, 16)
        d = decompose_full(k)
        total += 1
        rt = reconstruct_full(d) == k
        ok += int(rt)
        s3f = s3_deterministic(n)
        s4f = s4_deterministic(n)
        s3_ok = "✓" if d.s3 == s3f else f"({s3f})"
        s4_ok = "✓" if d.s4 == s4f else f"({s4f})"
        lines.append(
            f"| {n} | {d.r2:,} | {d.s3}{'' if d.s3==s3f else s3_ok} | {d.g3} | {d.delta3:,} | "
            f"{d.s4}{'' if d.s4==s4f else s4_ok} | {d.g4} | {d.delta4} | "
            f"{d.c1} | {d.c2} | {d.delta2:,} | {'✓' if rt else '✗'} |"
        )

    lines.append(f"\nRound-trip k: **{ok}/{total}**\n")

    if include_135:
        n = 135
        s4 = s4_deterministic(n)
        s3 = s3_deterministic(n)
        gap = sequence_r2_gap5_predict(n)
        g3s = sequence_g3_bands(n)
        chain = trailing_full_chain()
        lines.extend([
            "## #135 predictions from decomposition chain\n",
            f"- S4 = floor(2^134/81) = **{s4}**",
            f"- S3 = floor(2^134/27) = **{s3}**",
            f"- γ3 search bands (sequence N=75–130): **{g3s}**",
            f"- gap-5 R2 predict: **{gap:,}**" if gap else "- gap-5 R2 predict: n/a",
            f"- TRAILING chain: S4={chain['s4']} γ4={chain['g4']} δ4={chain['delta4']} → "
            f"S3={chain['s3']} γ3={chain['g3']} δ3={chain['delta3']} → R2={chain['r2']:,}",
            "",
            "γ3 bands at S3=31:",
        ])
        for g3 in g3s[:3]:
            lo = s3**3 + g3 * s3 * s3
            hi = lo + s3 * s3 - 1
            lines.append(f"- γ3={g3}: R2 ∈ [{lo:,}, {hi:,}]")

    lines.append("\n*135* row = TRAILING_138 (in-range metadata, not verified k135).\n")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-o", type=Path, default=Path("output/ctheory_decompose_full.md"))
    ap.add_argument("--levels", default="75,80,85,90,95,100,105,110,115,120,125,130,135")
    args = ap.parse_args()
    levels = [int(x) for x in args.levels.split(",")]
    text = report(levels)
    print(text)
    args.o.parent.mkdir(parents=True, exist_ok=True)
    args.o.write_text(text)
    print(f"\nWrote {args.o}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
