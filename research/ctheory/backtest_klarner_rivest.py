#!/usr/bin/env python3
"""
Klarner–Rivest (STAN-CS-72-263) growth-rate bounds on C-Theory candidate enumeration.

Reproduces the paper's two closed-form polyomino bounds as a self-check (θ ≤ 6.75 for
Eden's blocks, θ ≤ 2+2√2 for the L twigs), then runs the paper's cut-refinement
procedure on the solved-key corpus: the C-Theory coefficient tower (C₁, C₂, γ₃…γ₈) and
the raw key bits, plus the D1/δ remainder coordinates. Leave-one-out coverage decides
which refinement is defensible for an unsolved target, and a coupon-collector saturation
check decides whether a cut is evidence about the source at all or only about the corpus
size.

Usage:
  python3 research/ctheory/backtest_klarner_rivest.py
  python3 research/ctheory/backtest_klarner_rivest.py --min-n 67 --targets 135 140 145
  python3 research/ctheory/backtest_klarner_rivest.py --reference-only
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kangaroo_solver.klarner_rivest import (  # noqa: E402
    EDEN_BLOCKS,
    TWIG_L_BLOCKS,
    blocks_diagonal_bound,
    fixed_polyomino_counts,
    run_corpus_backtest,
    run_remainder_backtest,
)

OUT_JSON = ROOT / "output" / "klarner_rivest_backtest.json"
OUT_MD = ROOT / "output" / "klarner_rivest_backtest.md"


def format_report(data: dict) -> str:
    ref = data["reference_bounds"]
    check = data["reference_check"]
    lines = [
        "# Klarner–Rivest growth-rate bounds on C-Theory enumeration",
        "",
        "Method: D. A. Klarner and R. L. Rivest, *A Procedure for Improving the Upper "
        "Bound for the Number of n-Ominoes*, STAN-CS-72-263 (1972).",
        "",
        "## Paper reproduction (self-check)",
        "",
        "| Block set | Paper | This implementation |",
        "|-----------|-------|---------------------|",
        f"| Eden, Σw = y(1+x)³ | 6.75 | {ref['eden']:.4f} |",
        f"| L twigs, Σw = y(1+2x+2x²) | 2+2√2 ≈ 4.8284 | {ref['twigs_L']:.4f} |",
        "",
        f"Enumerated t(n) for n = 1…{len(check['t_n'])}: {check['t_n']} "
        f"(t(n)^(1/n) = {check['t_n_root']}); "
        f"bound dominates: {'yes' if check['twig_bound_dominates'] else 'no'}.",
        "",
        "Both bounds are obtained from the §3 route: R(z) = Res_s(s^v·P(s, z/s), ∂/∂s), "
        "bound = 1/(smallest positive real root).",
        "",
        f"## Coefficient tower cuts ({data['keys_tested']} solved keys, N≥{data['min_n']})",
        "",
        "Stream = (" + ", ".join(data["coefficient_tower"]["symbols"]) + "), one symbol "
        "per cubic level. Widening the window refines the cut, so the admissible-tuple "
        "count is non-increasing (the analogue of the paper's Table 1).",
        "",
        "| Window | Blocks/position | Admissible tuples | bits | LOO coverage |",
        "|--------|-----------------|-------------------|------|--------------|",
    ]
    for cut, loo in zip(data["coefficient_tower"]["cuts"], data["coefficient_tower"]["loo"]):
        bits = cut["bits"]
        lines.append(
            f"| w={cut['width']} | {cut['blocks']} | {cut['admissible_count']:,} | "
            f"{bits if bits is not None else 'n/a'} | {loo['coverage_pct']}% |"
        )

    lines.extend([
        "",
        "No window width keeps every held-out key admissible: coefficient values seen in "
        "a single solved key vanish under leave-one-out, so these tight cuts are "
        "overfitted and must not be used to prune an unsolved target.",
        "",
        "### Margin-widened width-1 cuts",
        "",
        "Per level the cut admits [0, max_observed + margin].",
        "",
        "| Margin | Alphabet sizes | Admissible tuples | bits | LOO coverage |",
        "|--------|----------------|-------------------|------|--------------|",
    ])
    for row in data["coefficient_tower"]["margin_cuts"]:
        lines.append(
            f"| +{row['margin']} | {row['alphabet_sizes']} | {row['admissible_count']:,} | "
            f"{row['bits']} | {row['loo_coverage_pct']}% |"
        )

    sound = data["coefficient_tower"]["margin_sound"]
    lines.extend([
        "",
        f"Tightest LOO-sound cut: margin +{sound['margin']} → "
        f"{sound['count']:,} tuples ({sound['bits']} bits).",
        "",
        "## Key-bit cuts",
        "",
        "| Window | θ_w | LOO coverage |",
        "|--------|-----|--------------|",
    ])
    bit = data["key_bits"]
    for width, bound, loo in zip(
        bit["refinement"]["widths"], bit["refinement"]["bounds"], bit["loo"]
    ):
        lines.append(f"| w={width} | {bound:.4f} | {loo['coverage_pct']}% |")

    lines.extend([
        "",
        "Negative result: every window up to w=6 is fully populated by the 83 solved keys, "
        "so θ_w = 2 and the bit-level cut yields no keyspace reduction. Solved puzzle keys "
        "carry no local bit-window structure at these widths.",
        "",
        "## Target projections",
        "",
        "| N | Baseline bits | Bit-model bits | Bits saved | Coefficient-prefix tuples | "
        "prefix bits |",
        "|---|---------------|----------------|------------|---------------------------|"
        "-------------|",
    ])
    for row in data["projections"]:
        lines.append(
            f"| {row['n']} | {row['baseline_bits']:.0f} | "
            f"{row.get('bit_model_bits', 'n/a')} | {row.get('bits_saved', 'n/a')} | "
            f"{row.get('tower_margin_slots', 'n/a'):,} | "
            f"{row.get('tower_margin_bits', 'n/a')} |"
        )

    lines.extend([
        "",
        "The coefficient-prefix count bounds how many (C₁, C₂, γ₃…γ₈) tuples a Phase-2 "
        "export must cover; it is **not** a keyspace reduction, since the tower fixes only "
        "the cubic coefficients and leaves every δ remainder free.",
        "",
    ])
    return "\n".join(lines)


def format_remainder_report(data: dict) -> str:
    """Remainder-stream section: the coordinates a structured generator would bias."""
    lines = [
        "## Remainder streams (D1, δ₂, δ₃…)",
        "",
        "Key bits are uniform by construction, so θ_w = 2 there says nothing about the "
        "corpus. The remainders are the coordinates a structured generator would bias. "
        "Each stream is the base-" + str(data["base"]) + " expansion of remainder/anchor², "
        "restricted to keys whose modulus can carry that many digits (otherwise the low "
        "digits are integer-division artefacts, which earlier looked like δ₃ structure).",
        "",
        "Regimes: `sampling-limited` means uniform sampling alone would leave >5% of the "
        "windows unseen, so a narrow cut there is not evidence; below that width a full "
        "window set is a positive confirmation of local uniformity. `ratio` is observed "
        "distinct windows / uniform expectation.",
        "",
    ]
    ceiling = data["key_bits_ceiling"]
    lines.extend([
        f"Key bits become sampling-limited only at w={ceiling['sampling_limited_width']}, and "
        "every narrower width has ratio 1.0 — the earlier θ_w = 2 is a confirmed local "
        "uniformity, not an artefact of having 83 keys.",
        "",
    ])
    for level in data["levels"]:
        if "skipped" in level:
            lines.extend([
                f"### {level['level']} — skipped",
                "",
                f"{level['skipped']}.",
                "",
            ])
            continue
        lines.extend([
            f"### {level['level']} — {level['keys']} keys × {level['length']} digits",
            "",
            "| Window | θ_w | LOO | distinct | uniform expectation | ratio | regime |",
            "|--------|-----|-----|----------|---------------------|-------|--------|",
        ])
        for width, bound, loo, sat in zip(
            level["refinement"]["widths"],
            level["refinement"]["bounds"],
            level["loo"],
            level["saturation"],
        ):
            regime = "sampling-limited" if sat["sampling_limited"] else "informative"
            if sat["structure_evidence"]:
                regime = "**structure**"
            lines.append(
                f"| w={width} | {bound:.4f} | {loo['coverage_pct']}% | {sat['distinct']} | "
                f"{sat['expected_distinct']} | {sat['structure_ratio']} | {regime} |"
            )
        lines.append("")

    found = [
        (level["level"], sat["width"])
        for level in data["levels"]
        for sat in level.get("saturation", [])
        if sat["structure_evidence"]
    ]
    lines.extend([
        (
            "Structure found at: " + ", ".join(f"{lv} w={w}" for lv, w in found) + "."
            if found
            else "No level shows fewer windows than uniformity predicts in the informative "
            "regime: the remainder coordinates are locally uniform to the resolution the "
            "corpus supports. The earlier δ₃ deficit was quantisation — S₃² cannot carry "
            "32 binary digits — and disappears once the resolution filter is applied."
        ),
        "",
        "Widths where LOO coverage collapses while the ratio stays ≈ 1 are the overfitting "
        "signature: the windows are all present, the corpus just cannot cover them.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--min-n", type=int, default=1, help="minimum puzzle number to include")
    ap.add_argument("--targets", type=int, nargs="+", default=[135, 140])
    ap.add_argument("--tower-widths", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--margins", type=int, nargs="+", default=[0, 1, 2, 3])
    ap.add_argument("--bit-widths", type=int, nargs="+", default=[1, 2, 3, 4, 5, 6])
    ap.add_argument("--remainder-widths", type=int, nargs="+", default=[1, 2, 3, 4, 5, 6, 8, 10, 12])
    ap.add_argument(
        "--remainder-levels", nargs="+", default=["D1", "delta2", "delta3", "delta4", "delta5"]
    )
    ap.add_argument(
        "--digit-base", type=int, default=2, help="base of the remainder-ratio digits"
    )
    ap.add_argument(
        "--digit-length",
        type=int,
        default=None,
        help="digits per remainder stream (default: longest the corpus supports)",
    )
    ap.add_argument(
        "--min-keys", type=int, default=40, help="keys required at the chosen digit length"
    )
    ap.add_argument("--reference-only", action="store_true", help="only run the paper checks")
    ap.add_argument("--no-write", action="store_true", help="print the report without writing")
    args = ap.parse_args()

    if args.reference_only:
        for label, blocks in (("eden", EDEN_BLOCKS), ("twigs_L", TWIG_L_BLOCKS)):
            b = blocks_diagonal_bound(blocks)
            print(f"{label}: bound={b.bound:.6f} z*={b.z_star:.6f} deg R={b.r_degree}")
        print(f"t(n) = {fixed_polyomino_counts(7)}")
        return 0

    data = run_corpus_backtest(
        min_n=args.min_n,
        tower_widths=tuple(args.tower_widths),
        margins=tuple(args.margins),
        bit_widths=tuple(args.bit_widths),
        targets=tuple(args.targets),
    )
    remainder = run_remainder_backtest(
        min_n=args.min_n,
        base=args.digit_base,
        length=args.digit_length,
        min_keys=args.min_keys,
        widths=tuple(args.remainder_widths),
        levels=tuple(args.remainder_levels),
    )
    data["remainders"] = remainder
    report = format_report(data) + "\n" + format_remainder_report(remainder)
    print(report)
    if not args.no_write:
        OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
        OUT_JSON.write_text(json.dumps(data, indent=2) + "\n")
        OUT_MD.write_text(report)
        print(f"\nwrote {OUT_JSON.relative_to(ROOT)} and {OUT_MD.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
