"""Generation reporting for the C-Theory self-improvement loop."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any, Iterable, Sequence

from .loop import GenerationRecord


def generation_to_dict(record: GenerationRecord) -> dict[str, Any]:
    return {
        "generation": record.generation,
        "min_n": record.min_n,
        "max_n": record.max_n,
        "test_suite": record.test_suite,
        "wall_time_s": record.wall_time_s,
        "params": asdict(record.params),
        "analysis": {
            "n_records": record.analysis.n_records,
            "success_rate": record.analysis.success_rate,
            "r2_hit_rate": record.analysis.r2_hit_rate,
            "delta2_hit_rate": record.analysis.delta2_hit_rate,
            "c1_hit_rate": record.analysis.c1_hit_rate,
            "p_hat": record.analysis.p_hat,
            "optimal_delta2_hints": record.analysis.optimal_delta2_hints,
            "optimal_r2_pct": record.analysis.optimal_r2_pct,
            "p_target": record.analysis.p_target,
            "estimated_slots": record.analysis.estimated_slots,
            "mean_time": record.analysis.mean_time,
        },
        "improvement": {
            "reason": record.improvement.reason,
            "old_params": asdict(record.improvement.old_params),
            "new_params": asdict(record.improvement.new_params),
        },
    }


def append_jsonl(path: str | Path, records: Iterable[GenerationRecord]) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a", encoding="utf-8") as fh:
        for record in records:
            fh.write(json.dumps(generation_to_dict(record), ensure_ascii=False) + "\n")
    return out


def print_trajectory_table(history: Sequence[GenerationRecord]) -> None:
    print("\n" + "=" * 88)
    print("SUMMARY – C-Theory Self-Improvement Dynamics")
    print("=" * 88)
    print(
        f"{'Gen':>4} | {'N≥':>4} | {'Tier':>7} | {'Δ2':>4} | {'R2%':>6} | "
        f"{'Success':>8} | {'p_hat':>6} | {'Slots':>6} | {'Wall(s)':>8}"
    )
    print("-" * 88)
    for r in history:
        p = r.improvement.old_params
        print(
            f"{r.generation:>4} | {r.min_n:>4} | {p.tier:>7} | "
            f"{p.max_delta2_hints:>4} | {p.r2_pct:>6.3f} | "
            f"{r.analysis.success_rate:>8.3f} | {r.analysis.p_hat:>6.3f} | "
            f"{r.analysis.estimated_slots:>6} | {r.wall_time_s:>8.3f}"
        )
    print("-" * 88)
    if history:
        last = history[-1]
        print(f"Final: tier={last.params.tier} Δ2={last.params.max_delta2_hints} "
              f"r2%={last.params.r2_pct:.3f} slots~{last.analysis.estimated_slots}")
    print("=" * 88)
