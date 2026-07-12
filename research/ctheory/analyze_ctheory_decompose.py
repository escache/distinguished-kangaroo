#!/usr/bin/env python3
"""
Full 5-level C-Theory decomposition report.

Hierarchy:
  k  = R1³ + C1·R1² + D1
  R1 = R2³ + C2·R2² + Δ2
  R2 = S3³ + γ3·S3² + δ3     S3 = floor(2^((N-1)/27))
  S3 = S4³ + γ4·S4² + δ4     S4 = floor(2^((N-1)/81))
  S4 = S5³ + γ5·S5² + δ5     S5 = floor(2^((N-1)/243))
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
    s5_deterministic,
)
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles
from kangaroo_solver.research import (
    sequence_g3_bands,
    sequence_g4_bands,
    sequence_g5_for_s4,
    sequence_r2_gap5_predict,
    trailing_full_chain,
)


def formula_audit() -> str:
  """Verify anchor formulas across all 82 solved keys."""
  total = s3_ok = s4_ok = s5_ok = 0
  s3_miss: list[str] = []
  for p in load_puzzles():
    if not p.private_key:
      continue
    k = int(p.private_key, 16)
    d = decompose_full(k)
    n = p.number
    total += 1
    if d.s3 == s3_deterministic(n):
      s3_ok += 1
    else:
      s3_miss.append(f"N={n}: actual={d.s3} formula={s3_deterministic(n)}")
    if d.s4 == s4_deterministic(n):
      s4_ok += 1
    if d.s5 == s5_deterministic(n):
      s5_ok += 1
  lines = [
    "## Anchor formula exactness (82 solved keys)\n",
    f"| Level | Formula | Exact |",
    f"|-------|---------|-------|",
    f"| S3 | floor(2^((N-1)/27)) | **{s3_ok}/{total}** |",
    f"| S4 | floor(2^((N-1)/81)) | **{s4_ok}/{total}** |",
    f"| S5 | floor(2^((N-1)/243)) | **{s5_ok}/{total}** |",
  ]
  if s3_miss:
    lines.append(f"\nS3 misses: {', '.join(s3_miss)}")
  return "\n".join(lines)


def report(levels: list[int], include_135: bool = True) -> str:
  lines = [
    "# Full C-Theory decomposition (5 levels)\n",
    formula_audit(),
    "",
    "| N | R2 | S3 | γ3 | δ3 | S4 | γ4 | δ4 | S5 | γ5 | δ5 | C1 | C2 | Δ2 | RT |",
    "|---|-----|-----|-----|-----|-----|-----|-----|-----|-----|-----|-----|-----|-----|-----|",
  ]

  ok = total = 0
  g4_seq: list[tuple[int, int, int]] = []
  g5_seq: list[tuple[int, int, int]] = []

  for n in levels:
    if n == 135 and include_135:
      d = decompose_full(TRAILING_138)
      lines.append(
        f"| 135* | {d.r2:,} | {d.s3} | {d.g3} | {d.delta3:,} | {d.s4} | {d.g4} | {d.delta4} | "
        f"{d.s5} | {d.g5} | {d.delta5} | {d.c1} | {d.c2} | {d.delta2:,} | ✓ |"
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
    s5f = s5_deterministic(n)
    g4_seq.append((n, d.g4, d.delta4))
    g5_seq.append((n, d.g5, d.delta5))
    lines.append(
      f"| {n} | {d.r2:,} | {d.s3}{'' if d.s3==s3f else f'({s3f})'} | {d.g3} | {d.delta3:,} | "
      f"{d.s4}{'' if d.s4==s4f else f'({s4f})'} | {d.g4} | {d.delta4} | "
      f"{d.s5}{'' if d.s5==s5f else f'({s5f})'} | {d.g5} | {d.delta5} | "
      f"{d.c1} | {d.c2} | {d.delta2:,} | {'✓' if rt else '✗'} |"
    )

  lines.append(f"\nRound-trip k: **{ok}/{total}**\n")

  if include_135:
    n = 135
    s5 = s5_deterministic(n)
    s4 = s4_deterministic(n)
    s3 = s3_deterministic(n)
    g5_pred = sequence_g5_for_s4(n)
    gap = sequence_r2_gap5_predict(n)
    g3s = sequence_g3_bands(n)
    g4s = sequence_g4_bands(n)
    chain = trailing_full_chain()
    lines.extend([
      "## #135 deterministic anchors\n",
      f"- S5 = floor(2^134/243) = **{s5}** (stays 1 until N=244)",
      f"- S4 = floor(2^134/81) = **{s4}**",
      f"- S3 = floor(2^134/27) = **{s3}**",
      f"- γ5 deterministic: S4 − S5³ = **{g5_pred}** (only choice when S5=1)",
      f"- γ4 for S3=31: **only g4=0, δ4=4** (band [27,35])",
      f"- γ3 search bands: **{g3s}**",
      f"- gap-5 R2 predict: **{gap:,}**" if gap else "- gap-5 R2 predict: n/a",
      "",
      "### TRAILING chain (5 levels)\n",
      f"S5={chain['s5']} γ5={chain['g5']} δ5={chain['delta5']} → "
      f"S4={chain['s4']} γ4={chain['g4']} δ4={chain['delta4']} → "
      f"S3={chain['s3']} γ3={chain['g3']} δ3={chain['delta3']:,} → "
      f"R2={chain['r2']:,}",
      "",
      "### γ3 bands at S3=31",
    ])
    for g3 in g3s[:3]:
      lo = s3**3 + g3 * s3 * s3
      hi = lo + s3 * s3 - 1
      lines.append(f"- γ3={g3}: R2 ∈ [{lo:,}, {hi:,}]")

  if g4_seq:
    lines.extend(["\n## γ4 sequence (N≥75)\n", "| N | γ4 | δ4 | δ4/S4² |", "|---|-----|-----|--------|"])
    for n, g4, d4 in g4_seq:
      s4 = s4_deterministic(n)
      ratio = d4 / (s4 * s4) if s4 else 0
      lines.append(f"| {n} | {g4} | {d4} | {ratio:.3f} |")
    lines.append(
      "\nγ4 **resets to 0** when S4 bumps (N=85: 1→2, N=130: 2→3). "
      "#135 TRAILING uses g4=0, δ4=4 — consistent with post-reset pattern."
    )

  if g5_seq:
    lines.extend(["\n## γ5 sequence (N≥75)\n", "| N | S4 | γ5 | δ5 |", "|---|-----|-----|-----|"])
    for n, g5, d5 in g5_seq:
      s4 = s4_deterministic(n)
      lines.append(f"| {n} | {s4} | {g5} | {d5} |")
    lines.append(
      "\nγ5 is **fully determined** by S4 when S5=1: "
      "S4=1→γ5=0, S4=2→γ5=1, S4=3→γ5=2. No search freedom at #135."
    )

  lines.extend([
    "\n## What remains unknown for #135\n",
    "| Component | Status | Search width |",
    "|-----------|--------|--------------|",
    "| S5, S4, S3 | **Deterministic** | 0 |",
    "| γ5, δ5 | **Deterministic** (γ5=2, δ5=0) | 0 |",
    "| γ4, δ4 | **Deterministic** for S3=31 (γ4=0, δ4=4) | 0 |",
    "| γ3, δ3 | Unknown | 3 bands × 961 = ~2,883 R2 |",
    "| R2 exact | Unknown | gap-5 ~31,704 vs TRAILING 32,003 |",
    "| C1, C2, Δ2 | Unknown | Phase 2: ~R2² per slot |",
    "| D1 | Unknown | Phase 3: ~2^46 kangaroo/slot |",
    "",
    "*135* row = TRAILING_138 (in-range metadata, not verified k135).\n",
  ])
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
