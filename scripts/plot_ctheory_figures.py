#!/usr/bin/env python3
"""Generate C-Theory figures for manuscript Appendix H (matplotlib)."""

from __future__ import annotations

import math
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import matplotlib.pyplot as plt

from kangaroo_solver.ctheory import (
    VERIFIED,
    fused_r2,
    r2_gap15,
    r2_gap5,
    r2_linreg,
    r2_pn_weighted,
    r2_search_window,
)
from kangaroo_solver.gpu_cost import GPU_THROUGHPUT_PROFILES

OUT = _ROOT / "papers" / "figures"


def fig_law45_log2_r2() -> None:
    """Empirical Law 4.5: log2(R2) vs N with FUSED and component models."""
    rows = sorted(VERIFIED, key=lambda r: r["N"])
    ns = [r["N"] for r in rows if r["N"] >= 40]
    log2_true = [math.log2(r["R2"]) for r in rows if r["N"] >= 40]

    n_line = list(range(40, 136))
    log2_fused = [math.log2(fused_r2(n)) for n in n_line]
    log2_lin = [math.log2(r2_linreg(n)) for n in n_line]
    log2_pn = [math.log2(r2_pn_weighted(n)) for n in n_line]

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.scatter(ns, log2_true, s=28, label="Solved keys (true R₂)", zorder=4, color="C0")

    ax.plot(n_line, log2_fused, color="C1", linewidth=2, label="FUSED (mean)")
    ax.plot(n_line, log2_lin, color="C2", linestyle="--", linewidth=1, label="linreg")
    ax.plot(n_line, log2_pn, color="C3", linestyle="--", linewidth=1, label="Pn-weighted (N−1)/9")

    g5_x, g5_y = [], []
    g15_x, g15_y = [], []
    for n in n_line:
        g5 = r2_gap5(n)
        g15 = r2_gap15(n)
        if g5 is not None:
            g5_x.append(n)
            g5_y.append(math.log2(g5))
        if g15 is not None:
            g15_x.append(n)
            g15_y.append(math.log2(g15))
    if g5_x:
        ax.plot(g5_x, g5_y, color="C4", linestyle=":", linewidth=1, label="gap-5")
    if g15_x:
        ax.plot(g15_x, g15_y, color="C5", linestyle=":", linewidth=1, label="gap-15")

    ax.scatter([135], [math.log2(32003)], color="red", marker="*", s=150, zorder=5, label="TRAILING #135")
    ax.axvline(135, color="gray", linestyle="--", alpha=0.4)
    ax.set_xlabel("Puzzle number N")
    ax.set_ylabel("log₂(R₂)")
    ax.set_title("Empirical Law 4.5 — R₂ scaling vs puzzle number")
    ax.legend(loc="upper left", fontsize=8)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "fig_law45_log2_r2.png", dpi=150)
    plt.close(fig)


def fig_r2_growth() -> None:
    rows = sorted(VERIFIED, key=lambda r: r["N"])
    ns = [r["N"] for r in rows if r["N"] >= 40]
    true = [r["R2"] for r in rows if r["N"] >= 40]
    pred = [fused_r2(n) for n in ns]
    lo, hi = [], []
    for n in ns:
        _, l, h = r2_search_window(n, 0.03)
        lo.append(l)
        hi.append(h)

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.scatter(ns, true, s=24, label="True R₂", zorder=3)
    ax.plot(ns, pred, color="C1", label="FUSED R₂", linewidth=1.5)
    ax.fill_between(ns, lo, hi, alpha=0.2, color="C1", label="±3% window")
    ax.axvline(135, color="gray", linestyle="--", alpha=0.6)
    ax.scatter([135], [32003], color="C3", marker="*", s=120, label="TRAILING R₂=32003", zorder=4)
    ax.set_yscale("log")
    ax.set_xlabel("Puzzle number N")
    ax.set_ylabel("R₂ (log scale)")
    ax.set_title("C-Theory FUSED R₂ vs solved keys (N≥40)")
    ax.legend(loc="upper left", fontsize=8)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "fig1_r2_growth.png", dpi=150)
    plt.close(fig)


def fig_loo_histogram() -> None:
    errs = []
    for row in VERIFIED:
        n = row["N"]
        if n < 40:
            continue
        t = row["R2"]
        p = fused_r2(n)
        errs.append(abs(t - p) / t * 100)

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.hist(errs, bins=15, color="steelblue", edgecolor="white")
    for pct, c in [(1, "red"), (3, "orange"), (5, "green")]:
        ax.axvline(pct, color=c, linestyle="--", linewidth=1, label=f"{pct}%")
    ax.set_xlabel("|R₂ true − FUSED| / R₂ true (%)")
    ax.set_ylabel("Count")
    ax.set_title(f"LOO FUSED error distribution (N≥40, n={len(errs)})")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "fig2_loo_histogram.png", dpi=150)
    plt.close(fig)


def fig_expected_work() -> None:
    """Honest expected-work comparison for puzzle #135 (post-retraction)."""
    bars = {
        "Classical\nkangaroo\n(~2^68)": 2**68.56,
        "Honest C-Theory\nslot fanout\n(~2^91)": 2**91.0,
        "Single slot\nD1 only\n(~2^47)": 2**47.28,
    }
    labels = list(bars.keys())
    vals = [math.log10(v) for v in bars.values()]

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.bar(labels, vals, color=["C3", "C1", "C0"])
    ax.set_ylabel("log₁₀ group operations")
    ax.set_title(
        "Puzzle #135: honest work comparison\n"
        "(per-slot D1 ops ≠ total expected work; see PUZZLE_STATUS_NOTE.md)"
    )
    ax.grid(True, axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "fig4_expected_work.png", dpi=150)
    plt.close(fig)


def fig_decomposition_tower() -> None:
    """Schematic: decomposed R-chain vs undecomposed remainder bit widths (#135)."""
    from kangaroo_solver.ctheory import decompose_extended

    k = 0x6D9392A16883F90903D5F78DA57AF07EB2
    ext = decompose_extended(k, max_level=8)
    labels = ["R₁", "R₂", "S₃", "S₄", "S₅", "S₆", "S₇", "S₈"]
    r_fields = ["r1", "r2", "s3", "s4", "s5", "s6", "s7", "s8"]
    rem_labels = ["D₁", "Δ₂", "δ₃", "δ₄", "δ₅", "δ₆", "δ₇", "δ₈"]
    rem_fields = ["d1", "delta2", "delta3", "delta4", "delta5", "delta6", "delta7", "delta8"]

    r_bits = [ext[f].bit_length() for f in r_fields]
    rem_bits = [ext[f].bit_length() for f in rem_fields]

    x = list(range(len(labels)))
    width = 0.35
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.bar([i - width / 2 for i in x], r_bits, width, label="Decomposed R/S", color="C0")
    ax.bar([i + width / 2 for i in x], rem_bits, width, label="Undecomposed remainder", color="C3")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Bit width")
    ax.set_title("C-Theory tower #135 — decomposed chain vs remainder digits")
    ax.legend(loc="upper right")
    ax.grid(True, axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "fig_ctheory_tower_p135.png", dpi=150)
    plt.close(fig)


def fig_undecomposed_fill_corpus() -> None:
    """Mean fill ratio (remainder / parent R²) across solved keys N≥67."""
    import analyze_undecomposed_levels as undecomp

    summary = undecomp.corpus_summary(min_n=1, max_level=5)
    order = ["d1", "delta2", "delta3", "delta4", "delta5"]
    labels = [summary[f]["symbol"] for f in order if f in summary]
    fills = [summary[f]["fill_ratio_mean"] for f in order if f in summary]

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(labels, fills, color="steelblue", edgecolor="white")
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Mean fill ratio (value / parent R²)")
    ax.set_title("Undecomposed remainders — corpus mean fill (solved keys)")
    ax.axhline(0.5, color="gray", linestyle="--", alpha=0.5, label="50%")
    ax.legend()
    ax.grid(True, axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "fig_undecomposed_fill.png", dpi=150)
    plt.close(fig)


def fig_gpu_cost_curve() -> None:
    slots = [1, 10, 25, 50, 99, 200, 500, 1881]
    gops = GPU_THROUGHPUT_PROFILES["RTX 4090"]
    gpus = 4
    ops_per = 2**47.28
    gpu_hours = []
    for s in slots:
        hours = (s * ops_per / gops) / gpus / 3600
        gpu_hours.append(hours * gpus)

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(slots, gpu_hours, marker="o")
    ax.set_xscale("log")
    ax.set_xlabel("D1 slots (log scale)")
    ax.set_ylabel("GPU-hours (4× RTX 4090 throughput)")
    ax.set_title("GPU-hours vs slot count (#135, ~2^47 ops/slot)")
    ax.grid(True, alpha=0.3)
    ax.axvline(99, color="gray", linestyle="--", alpha=0.5, label="focus tier")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "fig5_gpu_cost.png", dpi=150)
    plt.close(fig)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    fig_law45_log2_r2()
    fig_r2_growth()
    fig_loo_histogram()
    fig_expected_work()
    fig_decomposition_tower()
    fig_undecomposed_fill_corpus()
    fig_gpu_cost_curve()
    print(f"Wrote figures to {OUT}/")
    for p in sorted(OUT.glob("fig*.png")):
        print(f"  {p.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
