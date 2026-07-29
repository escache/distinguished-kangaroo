#!/usr/bin/env python3
"""Turn a solver benchmark log into measured GKeys/s and #135 tier ETAs.

Usage:
    python3 vultr/gpu_benchmark.py output/bench/rckangaroo.log --solver rckangaroo
    python3 vultr/gpu_benchmark.py output/bench/*.log --json output/gpu_benchmark.json
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from kangaroo_solver.gpu_bench import (  # noqa: E402
    SOLVERS,
    default_slot_ops,
    parse_log,
    report,
    write_report,
)
from kangaroo_solver.gpu_cost import GPU_PROFILES  # noqa: E402
from kangaroo_solver.wrapped_export import build_minimal_slots  # noqa: E402

DEFAULT_JSON = REPO / "output" / "gpu_benchmark.json"


def solver_from_name(path: Path) -> str:
    for solver in SOLVERS:
        if solver in path.name.lower():
            return solver
    raise SystemExit(f"cannot infer solver from {path.name}; pass --solver")


def minimal_slot_r1() -> int:
    slots = build_minimal_slots(135)
    d1 = [s for s in slots if s.get("phase3_mode") == "d1"]
    if not d1:
        raise SystemExit("minimal tier produced no D1 slots")
    return int(d1[0]["r1"])


def squash(name: str) -> str:
    return "".join(c for c in name.upper() if c.isalnum())


def format_summary(payload: dict) -> str:
    lines = [
        f"solver:     {payload['solver']}",
        f"throughput: {payload['gops_total']:.2f} GKeys/s total"
        f" ({payload['gops_per_gpu']:.2f} per GPU x {payload['gpu_count']})",
    ]
    for gpu in payload["gpus"]:
        turbo = "turbo" if gpu["turbo"] else "generic kernel"
        lines.append(
            f"  GPU {gpu['index']}: {gpu['name']} cap {gpu['compute_cap'] / 10:.1f}"
            f", {gpu['compute_units']} CUs, {turbo}"
        )
    # "A100 SXM" vs the driver's "NVIDIA A100-SXM4-80GB".
    detected = squash(payload["gpus"][0]["name"]) if payload["gpus"] else ""
    hardcoded = next(
        (gops / 1e9 for name, _, gops, _cap in GPU_PROFILES if squash(name) in detected),
        None,
    )
    if hardcoded:
        ratio = payload["gops_per_gpu"] / hardcoded
        lines.append(f"  vs gpu_cost.py profile ({hardcoded:.1f} GKeys/s): {ratio:.2f}x")
    for tier, eta in payload.get("puzzle135", {}).items():
        hours = eta["wall_hours"]
        pretty = f"{hours:.2f} h" if hours < 48 else f"{hours / 24:.1f} d"
        lines.append(f"  #135 {tier} (2^{eta['ops_bits']}): {pretty}")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("logs", nargs="+", type=Path, help="solver stdout logs")
    ap.add_argument("--solver", choices=SOLVERS, help="override solver detection")
    ap.add_argument("--json", type=Path, default=DEFAULT_JSON, help="report output path")
    ap.add_argument("--no-eta", action="store_true", help="skip #135 tier projections")
    args = ap.parse_args()

    slot_ops = None if args.no_eta else default_slot_ops(minimal_slot_r1())

    payloads = []
    for log in args.logs:
        if not log.is_file():
            raise SystemExit(f"missing log: {log}")
        solver = args.solver or solver_from_name(log)
        payload = report(parse_log(log.read_text(errors="replace"), solver), slot_ops=slot_ops)
        payload["log"] = str(log)
        payloads.append(payload)
        print(format_summary(payload))
        print()

    best = max(payloads, key=lambda p: p["gops_total"])
    out = dict(best)
    if len(payloads) > 1:
        out["all"] = payloads
        print(f"fastest: {best['solver']} at {best['gops_total']:.2f} GKeys/s")
    write_report(out, args.json)
    print(f"wrote {args.json}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
