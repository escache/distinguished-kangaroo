#!/usr/bin/env python3
"""
Export puzzle #140 GPU D1 kangaroo configs.

Improvements over the first pass:
  - FUSED R2 point is recalibratable (``--fused-weights``).  LOO on N>=100 favors
    a linreg-heavy blend, e.g. ``linreg=8,gap15=1,gap5=0``.
  - D1 narrowing uses ``calibrated_high_n`` by default: a widened ratio band
    [0.30, 1.00] covering all solved N>=100 (including #135's 0.9817 ratio).
  - C1 values are configurable via ``--c1-values`` to trade C1 diversity for R2
    coverage.  Using only C1=0 within the slot budget covers 384 distinct R2.

  .venv/bin/python export_p140_d1_gpu.py --max-slots 384 --gpus 8
  .venv/bin/python export_p140_d1_gpu.py --fused-weights linreg=8,gap15=1 --c1-values 0 --d1-preset calibrated_high_n
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import export_ctheory_gpu_d1
from kangaroo_solver.bec import (
    build_bec_envelope,
    enrich_config,
    finalize_manifest,
    slots_searched_from_configs,
)
from kangaroo_solver.ctheory import (
    DEFAULT_FUSED_WEIGHTS,
    d1_kangaroo_budget,
    d1_kangaroo_required_ops_interval,
    fused_r2,
    phase3_q_from_r1,
    puzzle_bounded_d1,
)
from kangaroo_solver.gpu_cost import estimate_batch
from kangaroo_solver.phase2 import enumerate_feasible_delta2
from kangaroo_solver.puzzle_db import get_puzzle
from kangaroo_solver.research import strategic_delta2_hints, two_phase_narrow_r2
from kangaroo_solver.wrapped_export import _slot_from_r2_job, manifest_summary


WINDOW = 7

# Heuristic solve-probability hyperparameters derived from solved N>=100 keys.
_SOLVED_C1_PRIOR: dict[int, float] | None = None
_PREDICTOR_LOO_STATS: dict[str, dict[str, float]] | None = None


def _solved_c1_prior() -> dict[int, float]:
    """Empirical C1 distribution for solved N>=100 puzzles."""
    global _SOLVED_C1_PRIOR
    if _SOLVED_C1_PRIOR is not None:
        return _SOLVED_C1_PRIOR
    from collections import Counter
    from kangaroo_solver.ctheory import decompose_full
    from kangaroo_solver.puzzle_db import load_puzzles

    counts: Counter = Counter()
    for p in load_puzzles():
        if p.solved and p.number >= 100 and p.private_key:
            d = decompose_full(int(p.private_key, 16))
            counts[d.c1] += 1
    total = sum(counts.values()) or 1
    _SOLVED_C1_PRIOR = {c: counts.get(c, 0) / total for c in (0, 1, 2)}
    return _SOLVED_C1_PRIOR


def _predictor_loo_stats() -> dict[str, dict[str, float]]:
    """LOO absolute-error statistics for the three R2 predictors on N>=100."""
    global _PREDICTOR_LOO_STATS
    if _PREDICTOR_LOO_STATS is not None:
        return _PREDICTOR_LOO_STATS
    from kangaroo_solver.ctheory import (
        decompose_full,
        r2_gap15,
        r2_gap5,
        r2_linreg,
    )
    from kangaroo_solver.puzzle_db import load_puzzles

    errs: dict[str, list[float]] = {"linreg": [], "gap5": [], "gap15": []}
    for p in load_puzzles():
        if not p.solved or p.number < 100 or not p.private_key:
            continue
        true = decompose_full(int(p.private_key, 16)).r2
        lin = r2_linreg(p.number)
        g5 = r2_gap5(p.number)
        g15 = r2_gap15(p.number)
        if g5 is None or g15 is None:
            continue
        errs["linreg"].append((lin - true) / true)
        errs["gap5"].append((g5 - true) / true)
        errs["gap15"].append((g15 - true) / true)
    _PREDICTOR_LOO_STATS = {}
    for name, e in errs.items():
        if not e:
            e = [0.0]
        _PREDICTOR_LOO_STATS[name] = {
            "mape": sum(abs(x) for x in e) / len(e),
        }
    return _PREDICTOR_LOO_STATS


def r2_mixture_score(n: int, r2: int) -> float:
    """Unnormalized Gaussian-mixture posterior score for an R2 value."""
    from kangaroo_solver.ctheory import r2_gap15, r2_gap5, r2_linreg

    stats = _predictor_loo_stats()
    preds = {"linreg": r2_linreg(n), "gap5": r2_gap5(n), "gap15": r2_gap15(n)}
    if preds["gap5"] is None or preds["gap15"] is None:
        # Fall back to single-point FUSED for small N where gap predictors unavailable.
        return -abs(r2 - preds["linreg"])
    total = 0.0
    inv_sum = 0.0
    for name, pred in preds.items():
        sigma = stats[name]["mape"] * pred
        w = 1.0 / stats[name]["mape"]
        total += w * math.exp(-0.5 * ((r2 - pred) / sigma) ** 2)
        inv_sum += w
    return total / inv_sum if inv_sum else total


def parse_fused_weights(spec: str) -> dict[str, float]:
    """Parse ``linreg=8,gap15=1,gap5=0`` into a weight dict."""
    weights: dict[str, float] = {}
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        k, _, v = part.partition("=")
        k, v = k.strip(), v.strip()
        if k not in ("linreg", "gap5", "gap15"):
            raise SystemExit(f"unknown fused weight key: {k}")
        weights[k] = float(v)
    return weights or DEFAULT_FUSED_WEIGHTS


def build_p140_slots(
    max_slots: int,
    c1_values: tuple[int, ...] = (0, 1, 2),
    c2_values: tuple[int, ...] = (0,),
    max_delta2_per_job: int = 1,
    fused_weights: dict[str, float] | None = None,
    ordering: str = "fused",
) -> list[dict]:
    """
    Build #140 GPU D1 slots.

    ``ordering``:
      - ``fused``: sort R2 by distance to the single FUSED point, then expand C1/Δ2.
      - ``solve_prob``: score each (R2, Δ2, C1) by a Gaussian-mixture R2 posterior
        × empirical C1 prior × exponential Δ2-hint decay, and take the top slots.
    """
    n = 140
    target = get_puzzle(n)
    if not target:
        raise SystemExit(f"puzzle #{n} not in database")
    lo, hi = target.range_min, target.range_max
    pub = target.public_key

    weights = fused_weights or DEFAULT_FUSED_WEIGHTS
    fused_val = fused_r2(n, weights=weights)
    r2_set = set(two_phase_narrow_r2(n, fused_weights=weights))

    c1_prior = _solved_c1_prior()
    tau_delta2 = 5.0

    if ordering == "fused":
        r2_order = sorted(r2_set, key=lambda r: (abs(r - fused_val), r))
    else:
        r2_order = sorted(r2_set, key=lambda r: r2_mixture_score(n, r), reverse=True)

    per_r2: dict[int, list[tuple[float, int, int, int, int]]] = {}
    for r2 in r2_order:
        r2_score = r2_mixture_score(n, r2) if ordering == "solve_prob" else 0.0
        per_r2[r2] = []
        for c2 in c2_values:
            hints = strategic_delta2_hints(r2, c2, lo, hi, n)
            hint_rank = -1
            for delta2, r1 in enumerate_feasible_delta2(
                r2, c2, lo, hi,
                stride=1,
                max_results=max_delta2_per_job,
                hints=hints,
                hints_only=True,
            ):
                hint_rank += 1
                for c1 in c1_values:
                    if ordering == "fused":
                        internal = (abs(r2 - fused_val), r2, hint_rank, c1)
                    else:
                        prob = max(r2_score, 0.0) * c1_prior.get(c1, 0.0) * math.exp(-hint_rank / tau_delta2)
                        internal = (-prob, r2, hint_rank, c1)
                    per_r2[r2].append((internal, r2, c2, delta2, c1))
        per_r2[r2].sort(key=lambda x: x[0])

    candidates: list[tuple[float, int, int, int, int]] = []
    for r2 in r2_order:
        for item in per_r2[r2]:
            candidates.append(item)
            if len(candidates) >= max_slots:
                break
        if len(candidates) >= max_slots:
            break

    slots: list[dict] = []
    seen: set[tuple[int, int, int, int]] = set()
    priority = 0
    for _sort_key, r2, c2, delta2, c1 in candidates:
        key = (r2, c2, delta2, c1)
        if key in seen:
            continue
        seen.add(key)
        r1 = r2**3 + c2 * r2**2 + delta2
        d1_lo, d1_hi = puzzle_bounded_d1(r1, c1, lo, hi)
        if d1_lo > d1_hi:
            continue
        slot = _slot_from_r2_job(
            n=n,
            prio=priority,
            r2=r2,
            c2=c2,
            delta2=delta2,
            c1=c1,
            label="narrow_two_phase_fused_ranked",
            window=WINDOW,
            lo=lo,
            hi=hi,
            pub=pub,
            target=target,
            delta2_mode="strategic",
        )
        if slot["phase3_mode"] != "d1":
            continue
        slot["solve_prob"] = float(-_sort_key[0]) if ordering == "solve_prob" else 0.0
        slots.append(slot)
        priority += 1
        if len(slots) >= max_slots:
            break

    slots.sort(key=lambda s: (s["priority"], s["r2"], s["c1"]))
    for i, s in enumerate(slots):
        s["id"] = i
    return slots


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--max-slots", type=int, default=384)
    ap.add_argument("--fused-weights", default="linreg=8,gap15=1", help="e.g. linreg=8,gap15=1 or linreg=3,gap5=1,gap15=1")
    ap.add_argument("--c1-values", default="0,1,2", help="comma-separated C1 values, default 0,1,2; use 0 for max R2 coverage")
    ap.add_argument("--max-delta2", type=int, default=1, help="strategic Δ2 hints per (R2,C2)")
    ap.add_argument("--ordering", default="fused", choices=("fused", "solve_prob"),
                    help="slot selection strategy")
    ap.add_argument("--d1-preset", default="calibrated_high_n", choices=(
        "full", "puzzle_bounded", "high_n_minmax", "two_phase_high_n", "calibrated_high_n",
    ))
    ap.add_argument("--d1-phase", type=int, default=1, choices=(1, 2))
    ap.add_argument("--gpus", type=int, default=8)
    ap.add_argument("-o", type=Path, default=Path("output/ctheory_gpu_d1_p140"))
    args = ap.parse_args()

    if args.max_slots < 96 or args.max_slots > 512:
        raise SystemExit("--max-slots must be between 96 and 512")

    c1_values = tuple(int(x.strip()) for x in args.c1_values.split(",") if x.strip() != "")
    if not c1_values or any(c not in (0, 1, 2) for c in c1_values):
        raise SystemExit("--c1-values must be a non-empty subset of {0,1,2}")

    fused_weights = parse_fused_weights(args.fused_weights)

    puzzle = 140
    out_dir: Path = args.o
    out_dir.mkdir(parents=True, exist_ok=True)

    target = get_puzzle(puzzle)
    if not target:
        raise SystemExit(f"puzzle #{puzzle} not in database")
    k_lo, k_hi = target.range_min, target.range_max
    fused_val = fused_r2(puzzle, weights=fused_weights)

    slots = build_p140_slots(
        args.max_slots,
        c1_values=c1_values,
        max_delta2_per_job=args.max_delta2,
        fused_weights=fused_weights,
        ordering=args.ordering,
    )

    configs: list[dict] = []
    cfg_idx = 0
    ops_per_slot: list[int] = []
    for s in slots:
        bounds_list = export_ctheory_gpu_d1._d1_bounds_for_slot(
            s, args.d1_preset, args.d1_phase, k_lo, k_hi,
        )
        for d1_lo, d1_hi, d1_phase in bounds_list:
            d1_lo, d1_hi, steps = d1_kangaroo_budget(
                s["r1"], for_gpu=True, d1_lo=d1_lo, d1_hi=d1_hi,
            )
            q = phase3_q_from_r1(s["pubkey"], s["r1"], s["c1"])
            phase_tag = f"_p{d1_phase}" if args.d1_preset == "two_phase_high_n" else ""
            name = f"p{puzzle}_d1_{cfg_idx:04d}_r{s['r2']}_c{s['c1']}{phase_tag}.txt"
            path = out_dir / name
            path.write_text(f"{d1_lo:x}\n{d1_hi:x}\n{q}\n")
            required = d1_kangaroo_required_ops_interval(d1_lo, d1_hi)
            ops_per_slot.append(required)
            width = d1_hi - d1_lo + 1
            fd = abs(s["r2"] - fused_val)
            cfg = {
                **{k: s[k] for k in ("id", "priority", "r2", "c2", "delta2", "r1", "c1", "r2_label")},
                "fused_distance": fd,
                "fused_distance_pct": round(100 * fd / fused_val, 4),
                "d1_preset": args.d1_preset,
                "d1_phase": d1_phase,
                "d1_lo": d1_lo,
                "d1_hi": d1_hi,
                "d1_required_ops": required,
                "max_steps": steps,
                "q": q,
                "width_bits": width.bit_length(),
                "file": str(path),
            }
            configs.append(enrich_config(cfg, s, puzzle))
            cfg_idx += 1

    cost = estimate_batch(
        [c["r1"] for c in configs],
        ops_per_slot_list=ops_per_slot,
        num_gpus=args.gpus,
        include_cost=True,
    )
    tier = f"p140_two_phase_{args.ordering}_ranked"
    avg_ops_bits = round(
        sum(math.log2(o) for o in ops_per_slot) / len(ops_per_slot), 2,
    )
    cost = {**cost, "ops_bits_per_slot": avg_ops_bits}

    manifest = finalize_manifest({
        **manifest_summary(puzzle, slots),
        "tier": tier,
        "ordering": args.ordering,
        "fused_weights": args.fused_weights,
        "c1_values": list(c1_values),
        "d1_preset": args.d1_preset,
        "d1_phase": args.d1_phase if args.d1_preset == "two_phase_high_n" else None,
        "count": len(configs),
        "cost_estimate": cost,
        "configs": configs,
        "bec": {
            **build_bec_envelope(
                n=puzzle,
                tier=tier,
                d1_preset=args.d1_preset,
                d1_phase=args.d1_phase if args.d1_preset == "two_phase_high_n" else None,
                pubkey=target.public_key,
                address=target.address,
                k_lo=k_lo,
                k_hi=k_hi,
            ),
            "slots_searched": slots_searched_from_configs(configs),
        },
    })
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))

    cost_text = (
        f"${cost['cost_usd']:.0f}" if cost.get("cost_usd") is not None
        else "n/a (set an hourly rate to estimate)"
    )
    print(f"Exported {len(configs)} GPU D1 configs → {out_dir}")
    print(
        f"  puzzle=#{puzzle} tier={tier}  d1_preset={args.d1_preset}  "
        f"ops≈2^{cost['ops_bits_per_slot']}  wall≈{cost['wall_hours']}h  "
        f"cost≈{cost_text} ({args.gpus}× {cost['gpu']})"
    )
    for c in configs[:5]:
        print(f"  id={c['id']} R2={c['r2']} C1={c['c1']} Δ2={c['delta2']} "
              f"fused_dist={c['fused_distance']:.0f} ({c['fused_distance_pct']:.4f}%)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
