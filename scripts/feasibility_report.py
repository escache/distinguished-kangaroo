#!/usr/bin/env python3
"""Honest feasibility / cost report for puzzle and recovery targets.

Answers "years and millions?" with numbers from this repo's own models:
  - Pollard kangaroo ops ≈ 2.08·√W  (kangaroo_solver.ctheory.kangaroo_ops)
  - GPU throughput from kangaroo_solver.gpu_cost (measured override if present)

  python3 scripts/feasibility_report.py
  python3 scripts/feasibility_report.py --json
  python3 scripts/feasibility_report.py --gpu RTX4090 --gpus 20 --puzzle 135
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from kangaroo_solver.ctheory import kangaroo_ops
from kangaroo_solver.gpu_cost import GPU_PROFILES, measured_gops
from kangaroo_solver.puzzle_db import get_puzzle, kangaroo_targets, load_puzzles

SECONDS_PER_YEAR = 365.25 * 24 * 3600

# Targets documented in output/PUZZLE_STATUS_NOTE.md (plus kangaroo-eligible puzzles).
SPECIAL_TARGETS: tuple[tuple[str, str, str], ...] = (
    ("#71", "address only — no pubkey", "≈2^70 address derivations; kangaroo N/A"),
    ("Block 1 w", "one signature", "needs second independent equation"),
    ("solve_user_signature (#160 nonce)", "pubkey exposed", "nonce k = puzzle #160 key → kangaroo ≈2^80"),
    ("Milk Sad / weak-entropy", "working scanners", "seed space only; drained wallets"),
)


@dataclass(frozen=True)
class GpuEstimate:
    gpu: str
    num_gpus: int
    gops: float
    wall_hours: float
    wall_days: float
    wall_years: float
    cost_usd: float | None
    hourly_rate: float


@dataclass(frozen=True)
class TargetReport:
    id: str
    status: str
    method: str
    ops_log2: float | None
    ops: float | None
    missing: str
    gpu: GpuEstimate | None = None


def _norm_gpu_name(name: str) -> str:
    key = name.upper().replace("_", " ").replace("-", " ")
    aliases = {
        "4090": "RTX 4090",
        "RTX4090": "RTX 4090",
        "5090": "RTX 5090",
        "A100": "A100 SXM",
    }
    return aliases.get(key.replace(" ", ""), key if key.startswith("RTX") else name)


def _profile(gpu_name: str) -> tuple[str, float, float]:
    norm = _norm_gpu_name(gpu_name)
    for name, rate, gops, _cap in GPU_PROFILES:
        if name == norm:
            measured = measured_gops()
            return name, rate, measured if measured else gops
    raise ValueError(f"unknown GPU {gpu_name!r}; choose from: {[p[0] for p in GPU_PROFILES]}")


def _gpu_estimate(ops: float, *, gpu_name: str, num_gpus: int) -> GpuEstimate:
    name, rate, gops = _profile(gpu_name)
    aggregate = max(gops * num_gpus, 1.0)
    wall_hours = ops / aggregate / 3600.0
    wall_days = wall_hours / 24.0
    wall_years = wall_hours * 3600.0 / SECONDS_PER_YEAR
    return GpuEstimate(
        gpu=name,
        num_gpus=num_gpus,
        gops=gops,
        wall_hours=wall_hours,
        wall_days=wall_days,
        wall_years=wall_years,
        cost_usd=wall_hours * num_gpus * rate,
        hourly_rate=rate,
    )


def _fmt_ops(ops: float | None) -> str:
    if ops is None:
        return "—"
    if ops <= 0:
        return "0"
    exp = math.log2(ops)
    if exp >= 40:
        return f"2^{exp:.1f}"
    if ops >= 1e9:
        return f"{ops / 1e9:.2f}×10⁹"
    return f"{ops:,.0f}"


def _fmt_duration(est: GpuEstimate) -> str:
    if est.wall_years >= 1:
        return f"{est.wall_years:.1f} yr"
    if est.wall_days >= 1:
        return f"{est.wall_days:.1f} d"
    if est.wall_hours >= 1:
        return f"{est.wall_hours:.1f} hr"
    return f"{est.wall_hours * 60:.1f} min"


def _fmt_cost(usd: float | None) -> str:
    if usd is None:
        return "—"
    if usd >= 1e6:
        return f"${usd / 1e6:.2f}M"
    if usd >= 1e3:
        return f"${usd / 1e3:.0f}k"
    return f"${usd:.0f}"


def kangaroo_target_report(
    puzzle_num: int,
    *,
    gpu_name: str,
    num_gpus: int,
) -> TargetReport:
    target = get_puzzle(puzzle_num)
    if target is None:
        raise ValueError(f"puzzle #{puzzle_num} not in database")
    if target.solved:
        return TargetReport(
            id=f"#{puzzle_num}",
            status="solved",
            method="—",
            ops_log2=None,
            ops=None,
            missing="already in corpus",
        )
    if not target.has_pubkey:
        bits = puzzle_num
        return TargetReport(
            id=f"#{puzzle_num}",
            status="unsolved",
            method="address brute force",
            ops_log2=float(bits),
            ops=2.0**bits,
            missing="public key (spend required)",
        )
    bits = puzzle_num - 1
    ops = kangaroo_ops(bits)
    return TargetReport(
        id=f"#{puzzle_num}",
        status="unsolved",
        method=f"plain kangaroo (W=2^{bits})",
        ops_log2=math.log2(ops),
        ops=ops,
        missing="GPU compute",
        gpu=_gpu_estimate(ops, gpu_name=gpu_name, num_gpus=num_gpus),
    )


def special_target_report(label: str, status: str, missing: str) -> TargetReport:
    ops: float | None = None
    ops_log2: float | None = None
    method = status
    if label.startswith("#71"):
        ops_log2 = 70.0
        ops = 2.0**70
        method = "address brute force"
    elif "160" in label:
        ops = kangaroo_ops(159)
        ops_log2 = math.log2(ops)
        method = "nonce recovery = ECDLP #160"
    elif label.startswith("Milk"):
        method = "mt19937(seed_u32) scan"
        ops_log2 = 32.0
        ops = 2.0**32
    return TargetReport(
        id=label,
        status="varies" if "working" in status else "blocked",
        method=method,
        ops_log2=ops_log2,
        ops=ops,
        missing=missing,
    )


def build_report(
    *,
    gpu_name: str,
    num_gpus: int,
    puzzles: list[int] | None = None,
) -> dict:
    rows: list[TargetReport] = []
    if puzzles is not None:
        for n in puzzles:
            rows.append(kangaroo_target_report(n, gpu_name=gpu_name, num_gpus=num_gpus))
    else:
        for n in sorted({p.number for p in kangaroo_targets()}):
            rows.append(kangaroo_target_report(n, gpu_name=gpu_name, num_gpus=num_gpus))
        for label, status, missing in SPECIAL_TARGETS:
            rows.append(special_target_report(label, status, missing))
    measured = measured_gops()
    return {
        "gpu": _norm_gpu_name(gpu_name),
        "num_gpus": num_gpus,
        "throughput_gops_per_gpu": round((_profile(gpu_name)[2]) / 1e9, 2),
        "measured_override": measured is not None,
        "note": "C-Theory slot pipeline retracted; plain kangaroo only for pubkey-known puzzles.",
        "targets": [asdict(r) for r in rows],
    }


def render_text(data: dict) -> str:
    lines = [
        "Feasibility report (honest kangaroo / brute-force model)",
        f"GPU: {data['num_gpus']}× {data['gpu']} @ {data['throughput_gops_per_gpu']} GKeys/s each"
        + (" (measured)" if data["measured_override"] else " (catalog)"),
        "",
        f"{'Target':<28} {'Method':<28} {'Ops':>10}  {'Wall':>10}  {'Cost':>8}  Missing",
        "-" * 110,
    ]
    for row in data["targets"]:
        est = row.get("gpu")
        wall = _fmt_duration(GpuEstimate(**est)) if est else "—"
        cost = _fmt_cost(est["cost_usd"]) if est else "—"
        lines.append(
            f"{row['id']:<28} {row['method'][:28]:<28} {_fmt_ops(row['ops']):>10}  {wall:>10}  {cost:>8}  {row['missing']}"
        )
    lines.extend(
        [
            "",
            data["note"],
            "See output/PUZZLE_STATUS_NOTE.md for per-target narrative.",
        ]
    )
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gpu", default="RTX 4090", help="GPU profile name (default: RTX 4090)")
    ap.add_argument("--gpus", type=int, default=1, help="parallel GPUs on one job")
    ap.add_argument("--puzzle", type=int, action="append", help="limit to puzzle number(s)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    data = build_report(gpu_name=args.gpu, num_gpus=args.gpus, puzzles=args.puzzle)
    if args.json:
        print(json.dumps(data, indent=2))
    else:
        print(render_text(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
