"""Generation reporting: JSONL logging and optional trajectory plots.

These helpers are intentionally soft-dependent on matplotlib so the core
simulation stays dependency-light. Missing matplotlib yields a text-only
summary with a clear note — never a hard failure.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any, Iterable, Sequence

from .loop import GenerationRecord


def generation_to_dict(record: GenerationRecord) -> dict[str, Any]:
    """Flatten a ``GenerationRecord`` into a JSON-serialisable dict."""
    return {
        "generation": record.generation,
        "bit_length": record.bit_length,
        "primary_n": record.primary_n,
        "trials": record.trials,
        "trials_used": record.improvement.old_trials,
        "success_rate": record.analysis.success_rate,
        "p_hat": record.analysis.p_hat,
        "raw_p_hat": record.analysis.raw_p_hat,
        "optimal_trials": (
            None
            if record.analysis.optimal_trials == float("inf")
            else record.analysis.optimal_trials
        ),
        "mean_time": record.analysis.mean_time,
        "wall_time_s": record.wall_time_s,
        "order_method": record.order_method,
        "bit_step": record.bit_step,
        "converged": record.converged,
        "improvement": asdict(record.improvement),
        "quantum": {
            "logical_qubits": record.quantum.logical_qubits,
            "physical_qubits": record.quantum.physical_qubits,
            "code_distance": record.quantum.code_distance,
            "total_gates": record.quantum.total_gates,
        },
    }


def append_jsonl(path: str | Path, records: Iterable[GenerationRecord]) -> Path:
    """Append one JSON object per generation to ``path`` (create parents)."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a", encoding="utf-8") as fh:
        for record in records:
            fh.write(json.dumps(generation_to_dict(record), ensure_ascii=False) + "\n")
    return out


def print_trajectory_table(history: Sequence[GenerationRecord]) -> None:
    """Print a compact text summary of the self-improvement trajectory."""
    print("\n" + "=" * 78)
    print("SUMMARY – Self-Improvement Dynamics")
    print("=" * 78)
    print(
        f"{'Gen':>4} | {'Bits':>5} | {'Trials':>7} | {'Success':>8} | "
        f"{'k_opt':>6} | {'Time (s)':>10} | {'Finder':>8}"
    )
    print("-" * 78)
    for r in history:
        opt = r.analysis.optimal_trials
        opt_s = "inf" if opt == float("inf") else str(int(opt))
        print(
            f"{r.generation:>4} | {r.bit_length:>5} | {r.improvement.old_trials:>7} | "
            f"{r.analysis.success_rate:>8.4f} | {opt_s:>6} | "
            f"{r.wall_time_s:>10.4f} | {r.order_method:>8}"
        )
    print("-" * 78)
    print("All period finding is classical (BSGS / Brent / kangaroo / rust).")
    print("=" * 78)


def plot_trajectories(
    history: Sequence[GenerationRecord],
    path: str | Path,
    *,
    p_target: float = 0.92,
) -> Path | None:
    """Save a 3-panel trajectory figure. Returns ``None`` if matplotlib missing."""
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("[Visualization] Matplotlib not available; skipping plot.")
        return None

    if not history:
        return None

    bits = [r.bit_length for r in history]
    success = [r.analysis.success_rate for r in history]
    trials = [r.improvement.old_trials for r in history]
    comp_k = [
        (r.analysis.optimal_trials if r.analysis.optimal_trials != float("inf") else trials[i])
        for i, r in enumerate(history)
    ]
    wtime = [r.wall_time_s for r in history]
    finder = history[0].order_method

    fig, axes = plt.subplots(3, 1, figsize=(10, 9), sharex=True)

    axes[0].plot(bits, success, marker="o", color="#1f77b4")
    axes[0].axhline(p_target, color="red", linestyle="--", label=f"Target {p_target}")
    axes[0].set_ylabel("Observed Success Rate")
    axes[0].legend()
    axes[0].grid(True, alpha=0.3)

    axes[1].plot(bits, trials, marker="s", label="Actual trials", color="#2ca02c")
    axes[1].plot(bits, comp_k, marker="^", label="Computed k*", color="#ff7f0e", linestyle="--")
    axes[1].set_ylabel("Trial Count")
    axes[1].legend()
    axes[1].grid(True, alpha=0.3)

    axes[2].plot(bits, wtime, marker="d", color="#d62728")
    axes[2].set_ylabel("Wall Time per Generation (s)")
    axes[2].set_xlabel("Bit Length")
    axes[2].grid(True, alpha=0.3)

    plt.suptitle(f"Classical Shor Simulation Trajectory ({finder} backend)")
    plt.tight_layout()

    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out
