#!/usr/bin/env python3
"""Generate C-Theory figures for manuscript Appendix H (matplotlib)."""

from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib.pyplot as plt

from kangaroo_solver.ctheory import VERIFIED, fused_r2, r2_search_window

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "papers" / "figures"
BACKTEST = ROOT / "output" / "ctheory_backtest.json"


def fig_r2_growth() -> None:
    rows = sorted(VERIFIED, key=lambda r: r["N"])
    ns = [r["N"] for r in rows if r["N"] >= 40]
    true = [r["R2"] for r in rows if r["N"] >= 40]
    pred = [fused_r2(n) for n in ns]
    lo = []
    hi = []
    for n in ns:
        _, l, h = r2_search_window(n, 0.03)
        lo.append(l)
        hi.append(h)

    fig, ax = plt.subplots(figsize=(10, 6))
    ax.scatter(ns, true, s=24, label="True R₂", zorder=3)
    ax.plot(ns, pred, color="C1", label="FUSED R₂", linewidth=1.5)
    ax.fill_between(ns, lo, hi, alpha=0.2, color="C1", label="±3% window")
    ax.axvline(135, color="gray", linestyle="--", alpha=0.6, label="N=135 (unsolved)")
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
    classical = 2 ** 68.56
    bars = {
        "Classical\nkangaroo": classical,
        "Minimal\n(1 slot, p=0.21)": 2**49.5,
        "Focus tier\n(99 slots, p=0.67)": 2**54.5,
        "Normal ±3%\n(~891 slots)": 2**57.6,
    }
    labels = list(bars.keys())
    vals = [math.log10(v) for v in bars.values()]

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.bar(labels, vals, color=["C3", "C2", "C1", "C0"])
    ax.set_ylabel("log₁₀ expected group operations")
    ax.set_title("Puzzle #135: expected work comparison")
    ax.grid(True, axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "fig4_expected_work.png", dpi=150)
    plt.close(fig)


def fig_gpu_cost_curve() -> None:
    slots = [1, 10, 25, 50, 99, 200, 500, 1881]
  # ±3% R2 count at 135
    rate, gops, gpus = 0.69, 3e9, 4
    ops_per = 2**47.28
    costs = []
    for s in slots:
        hours = (s * ops_per / gops) / gpus / 3600
        costs.append(hours * gpus * rate)

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(slots, costs, marker="o")
    ax.set_xscale("log")
    ax.set_xlabel("D1 slots (log scale)")
    ax.set_ylabel("Estimated USD (4× RTX 4090)")
    ax.set_title("GPU cost vs slot count (#135, ~2^47 ops/slot)")
    ax.grid(True, alpha=0.3)
    ax.axvline(99, color="gray", linestyle="--", alpha=0.5, label="focus tier")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "fig5_gpu_cost.png", dpi=150)
    plt.close(fig)


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    fig_r2_growth()
    fig_loo_histogram()
    fig_expected_work()
    fig_gpu_cost_curve()
    print(f"Wrote figures to {OUT}/")
    for p in sorted(OUT.glob("fig*.png")):
        print(f"  {p.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
