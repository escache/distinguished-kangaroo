#!/usr/bin/env python3
"""
ECDLP reduction research: rank search windows, estimate kangaroo cost,
export GPU configs, benchmark fast kangaroo, verify GLV.

Usage:
  python ecdlp_reduction_research.py report
  python ecdlp_reduction_research.py export --top 15
  python ecdlp_reduction_research.py benchmark
  python ecdlp_reduction_research.py glv-check
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from kangaroo_solver.block1 import PUBLIC_KEY_COMPRESSED, TRAILING_138, get_block1_target
from kangaroo_solver.export import export_kangaroo_config
from kangaroo_solver.glv import glv_decompose, glv_half_bits, verify_glv
from kangaroo_solver.kangaroo import pollard_kangaroo, pollard_kangaroo_fast
from kangaroo_solver.reduction_export import export_reduction_targets
from kangaroo_solver.reduction import (
    candidate_windows,
    kangaroo_ops_estimate,
    optimal_dp_bits,
    rank_windows,
    reduction_techniques,
    trailing_bit_range,
)

OUT = Path("output")
REPORT_MD = OUT / "ecdlp_reduction_research.md"
REPORT_JSON = OUT / "ecdlp_reduction_research.json"
EXPORT_DIR = OUT / "forward" / "reduction_windows"


def cmd_report() -> int:
    windows = candidate_windows()
    ranked = rank_windows(windows)
    techniques = reduction_techniques()

    lo66, hi66 = trailing_bit_range(66)
    full_ops = kangaroo_ops_estimate(256)
    trail_ops = kangaroo_ops_estimate(66)
    p135_ops = kangaroo_ops_estimate(134)

    # GLV analysis on TRAILING center (if key were near center).
    k1, k2 = glv_decompose(TRAILING_138)
    glv_info = {
        "trailing_glv_k1_bits": k1.bit_length(),
        "trailing_glv_k2_bits": k2.bit_length(),
        "note": "GLV splits any scalar into ~128+128; does not alone narrow interval",
    }

    payload = {
        "techniques": techniques,
        "glv": glv_info,
        "complexity": {
            "full_256bit_ops": full_ops,
            "trailing_66bit_ops": trail_ops,
            "puzzle135_134bit_ops": p135_ops,
            "speedup_trailing_vs_full": full_ops / trail_ops,
            "speedup_135_vs_full": full_ops / p135_ops,
        },
        "trailing_66": {"lo": hex(lo66), "hi": hex(hi66), "dp_bits": optimal_dp_bits(hi66 - lo66 + 1)},
        "top_windows": ranked[:25],
        "total_windows": len(ranked),
    }

    OUT.mkdir(parents=True, exist_ok=True)
    REPORT_JSON.write_text(json.dumps(payload, indent=2))

    lines = [
        "# ECDLP reduction research — speed & space",
        "",
        "## Complexity estimates (Pollard kangaroo group ops ≈ 2.08·√W)",
        "",
        f"| Range | Bits | Est. ops | vs full 2^256 |",
        f"|-------|------|----------|---------------|",
        f"| Full secp256k1 | 256 | {full_ops:.2e} | 1× |",
        f"| Trailing-66 window | 66 | {trail_ops:.2e} | {full_ops/trail_ops:.2e}× |",
        f"| Puzzle #135 full | 134 | {p135_ops:.2e} | {full_ops/p135_ops:.2e}× |",
        "",
        "## Implemented techniques",
        "",
        "| Technique | Space | Speed | Status |",
        "|-----------|-------|-------|--------|",
    ]
    for t in techniques:
        lines.append(
            f"| {t['technique']} | {t['space_factor']} | {t['speed_factor']} | {t['status']} |"
        )

    lines += [
        "",
        "## GLV decomposition (TRAILING center)",
        "",
        f"- k1 bits: {glv_info['trailing_glv_k1_bits']}",
        f"- k2 bits: {glv_info['trailing_glv_k2_bits']}",
        f"- {glv_info['note']}",
        "",
        "## Top search windows (lowest estimated cost first)",
        "",
        "| Rank | Label | Bits | Est.ops | DP bits | #135 overlap |",
        "|------|-------|------|---------|---------|--------------|",
    ]
    for i, row in enumerate(ranked[:20], 1):
        p135 = row["puzzle135"]
        ov = f"{p135.get('overlap_bits', 0)}b" if p135.get("overlaps") else "—"
        lines.append(
            f"| {i} | {row['label']} | {row['bits']} | {row['ops_2sqrt']} | {row['dp_bits']} | {ov} |"
        )

    lines += [
        "",
        "## Recommended next actions",
        "",
        "1. **GPU RCKangaroo** on top-ranked windows — export via `ecdlp_reduction_research.py export`",
        "2. **Merge** `output/dp_set_for_merge.txt` with GPU workfiles (11 binary DPs)",
        "3. **Sweep** untried centers at 58–74 bits: `ecdlp_reduction_research.py export-targets`",
        "4. **Decode** DP metadata gaps: `kangaroo_solver/dp_gap_decoder.py` → gap centers",
        "5. **BSGS** any ≤40-bit sub-window inside trailing metadata",
        "6. **GLV 2D kangaroo** (not yet coded) if trailing hypothesis fails — splits 256→128+128",
        "",
        f"Machine-readable: `{REPORT_JSON.name}`",
    ]

    REPORT_MD.write_text("\n".join(lines) + "\n")
    print(REPORT_MD.read_text())
    return 0


def cmd_export_targets(bit_min: int, bit_max: int, gap_file: str | None) -> int:
    manifest = export_reduction_targets(
        EXPORT_DIR.parent / "reduction_windows",
        bit_min=bit_min,
        bit_max=bit_max,
        gap_file=gap_file,
    )
    print(f"Exported reduction windows ({bit_min}–{bit_max} bits)")
    for slug, info in manifest["targets"].items():
        print(f"  {slug}: {info['config_count']} configs → {info['directory']}")
    if manifest.get("gap_decode"):
        print(f"  gap decode: {manifest['gap_decode']}")
    print(f"\nManifest: {EXPORT_DIR.parent / 'reduction_windows' / 'manifest.json'}")
    return 0


def cmd_export(top: int) -> int:
    ranked = rank_windows(candidate_windows())
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    manifest: list[str] = ["# Reduction window kangaroo configs", ""]
    for i, row in enumerate(ranked[:top], 1):
        lo = int(row["lo"], 16)
        hi = int(row["hi"], 16)
        label = row["label"].replace("/", "_").replace("±", "pm")
        fname = f"{i:02d}_{label}.txt"
        target = get_block1_target(range_min=lo, range_max=hi)
        export_kangaroo_config(target, EXPORT_DIR / fname)
        manifest.append(
            f"{fname}\n"
            f"  label={row['label']} bits={row['bits']} ops≈{row['ops_2sqrt']}\n"
            f"  rckangaroo -range {row['lo']} {row['hi']} -pub {PUBLIC_KEY_COMPRESSED}\n"
        )
    (EXPORT_DIR / "manifest.txt").write_text("\n".join(manifest) + "\n")
    print(f"Exported {min(top, len(ranked))} configs to {EXPORT_DIR}/")
    print((EXPORT_DIR / "manifest.txt").read_text())
    return 0


def cmd_benchmark() -> int:
    # Use a small window so benchmark finishes on CPU; extrapolate to trailing-66.
    lo, hi = 1 << 23, (1 << 24) - 1
    steps = 500_000
    print(f"Benchmark 2^{hi.bit_length()-1} window, {steps:,} wild steps each\n")

    t0 = time.time()
    pollard_kangaroo(PUBLIC_KEY_COMPRESSED, lo, hi, max_wild_steps=steps, seed=1)
    t_std = time.time() - t0

    t0 = time.time()
    pollard_kangaroo_fast(PUBLIC_KEY_COMPRESSED, lo, hi, max_wild_steps=steps, seed=1)
    t_fast = time.time() - t0

    speedup = t_std / t_fast if t_fast > 0 else 0
    result = {
        "steps": steps,
        "standard_sec": round(t_std, 2),
        "fast_sec": round(t_fast, 2),
        "speedup": round(speedup, 2),
    }
    print(json.dumps(result, indent=2))
    return 0


def cmd_glv_check() -> int:
    ok = verify_glv()
    k1, k2 = glv_decompose(TRAILING_138)
    print(f"GLV verify: {'OK' if ok else 'FAIL'}")
    print(f"TRAILING_138 → k1={k1.bit_length()}b k2={k2.bit_length()}b")
    print(f"glv_half_bits: {glv_half_bits(TRAILING_138)}")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="ECDLP reduction research")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("report", help="Write reduction research report")
    ex = sub.add_parser("export", help="Export top kangaroo window configs (Block1 only)")
    ex.add_argument("--top", type=int, default=15)
    ext = sub.add_parser(
        "export-targets",
        help="Export 58–74b windows for Block1, signer, and puzzle #135",
    )
    ext.add_argument("--bit-min", type=int, default=58)
    ext.add_argument("--bit-max", type=int, default=74)
    ext.add_argument(
        "--gap-file",
        default="solver_data/original_binary_input.txt",
        help="Binary DP file for gap metadata decode",
    )
    sub.add_parser("benchmark", help="Compare standard vs fast kangaroo")
    sub.add_parser("glv-check", help="Verify GLV implementation")
    args = ap.parse_args()

    if args.cmd == "report":
        return cmd_report()
    if args.cmd == "export":
        return cmd_export(args.top)
    if args.cmd == "export-targets":
        return cmd_export_targets(args.bit_min, args.bit_max, args.gap_file)
    if args.cmd == "benchmark":
        return cmd_benchmark()
    if args.cmd == "glv-check":
        return cmd_glv_check()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
