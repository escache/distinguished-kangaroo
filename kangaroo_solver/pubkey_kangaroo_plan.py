"""Order Pollard kangaroo jobs on pubkey-known puzzles using C-Theory R2 bands.

A public point Q = kG lets kangaroo run on any subinterval of the puzzle range.
C-Theory digits do not shrink that interval unless they are independently known.
What they do provide is a contiguous ninth-root band around FUSED R2.

Splitting the range into many D1 slots costs ~Σ √w_i, which is larger than
√W for the full interval. This planner therefore emits at most three kangaroo
jobs that partition the puzzle:

1. probe — merged FUSED (and in-lattice gap5) ±pct R2 band
2. complement below the probe
3. complement above the probe

Expected ops vs one full-interval kangaroo depend on the probe hit rate.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .ctheory import decompose_full, fused_r2, int_cbrt
from .export import export_kangaroo_interval
from .hunt_plan import anchor_r2_targets  # recorded on the plan; not unioned into the probe
from .puzzle_db import PuzzleTarget, get_puzzle, load_puzzles

KANGAROO_FACTOR = 2.08
DEFAULT_PCT = 0.005
HIGH_N_LOO_FLOOR = 90


def ninth_root(n: int) -> int:
    """Integer ninth root: floor(k**(1/9)) = cbrt(cbrt(k))."""
    return int_cbrt(int_cbrt(n))


def kangaroo_ops_width(width: int) -> float:
    if width <= 0:
        return 0.0
    return KANGAROO_FACTOR * math.sqrt(width)


def legal_r2_range(target: PuzzleTarget) -> tuple[int, int]:
    return ninth_root(target.range_min), ninth_root(target.range_max)


def r2_to_key_interval(r2_lo: int, r2_hi: int, target: PuzzleTarget) -> tuple[int, int] | None:
    lo = max(target.range_min, r2_lo**9)
    hi = min(target.range_max, (r2_hi + 1) ** 9 - 1)
    if lo > hi:
        return None
    return lo, hi


def clip_r2_window(center: int, pct: float, r2_lo: int, r2_hi: int) -> tuple[int, int]:
    half = max(0.0, pct)
    lo = max(r2_lo, int(math.floor(center * (1.0 - half))))
    hi = min(r2_hi, int(math.ceil(center * (1.0 + half))))
    if lo > hi:
        lo = hi = min(max(center, r2_lo), r2_hi)
    return lo, hi


def merge_r2_windows(windows: list[tuple[int, int]]) -> tuple[int, int] | None:
    if not windows:
        return None
    lo = min(w[0] for w in windows)
    hi = max(w[1] for w in windows)
    return lo, hi


@dataclass(frozen=True)
class KangarooJob:
    name: str
    role: str
    r2_lo: int | None
    r2_hi: int | None
    k_lo: int
    k_hi: int
    width: int
    ops: float
    ops_vs_full: float


def _job(name: str, role: str, k_lo: int, k_hi: int, full_ops: float,
         r2_lo: int | None = None, r2_hi: int | None = None) -> KangarooJob:
    width = k_hi - k_lo + 1
    ops = kangaroo_ops_width(width)
    return KangarooJob(
        name=name,
        role=role,
        r2_lo=r2_lo,
        r2_hi=r2_hi,
        k_lo=k_lo,
        k_hi=k_hi,
        width=width,
        ops=ops,
        ops_vs_full=ops / full_ops if full_ops else 0.0,
    )


def probe_r2_window(target: PuzzleTarget, pct: float = DEFAULT_PCT) -> tuple[int, int]:
    """FUSED ±pct only. Extra anchors (gap5, linreg) widen the probe and erase the √W cut."""
    r2_lo, r2_hi = legal_r2_range(target)
    fused = int(round(fused_r2(target.number)))
    return clip_r2_window(fused, pct, r2_lo, r2_hi)


def plan_pubkey_kangaroo(target: PuzzleTarget, pct: float = DEFAULT_PCT) -> dict[str, Any]:
    if not target.public_key:
        raise ValueError(f"puzzle #{target.number} has no public key")
    full_width = target.range_max - target.range_min + 1
    full_ops = kangaroo_ops_width(full_width)
    r2_lo, r2_hi = legal_r2_range(target)
    probe_lo, probe_hi = probe_r2_window(target, pct)
    probe_iv = r2_to_key_interval(probe_lo, probe_hi, target)
    if probe_iv is None:
        raise ValueError("empty probe interval")
    jobs = [
        _job("probe", "fused_r2_band", probe_iv[0], probe_iv[1], full_ops, probe_lo, probe_hi)
    ]
    if target.range_min < probe_iv[0]:
        jobs.append(_job("complement_low", "complement", target.range_min, probe_iv[0] - 1, full_ops))
    if probe_iv[1] < target.range_max:
        jobs.append(_job("complement_high", "complement", probe_iv[1] + 1, target.range_max, full_ops))
    probe_ops = jobs[0].ops
    complement_ops = sum(j.ops for j in jobs if j.role == "complement")
    exhaust_ops = probe_ops + complement_ops
    loo = high_n_loo_hit_rate(pct)
    p = loo["hit_rate"]
    expected_ops = probe_ops + (1.0 - p) * complement_ops if p is not None else None
    return {
        "puzzle": target.number,
        "address": target.address,
        "public_key": target.public_key,
        "pct": pct,
        "legal_r2": [r2_lo, r2_hi],
        "fused_r2": fused_r2(target.number),
        "anchors": [
            {"r2": a.r2, "label": a.label, "source": a.source}
            for a in anchor_r2_targets(target.number)
            if r2_lo <= a.r2 <= r2_hi
        ],
        "full_width": full_width,
        "full_ops": full_ops,
        "full_ops_bits": math.log2(full_ops) if full_ops else 0.0,
        "probe_mass": jobs[0].width / full_width,
        "jobs": [asdict(j) for j in jobs],
        "exhaust_ops_vs_full": exhaust_ops / full_ops,
        "loo": loo,
        "expected_ops_vs_full": (expected_ops / full_ops) if expected_ops is not None else None,
        "notes": [
            "Run jobs in listed order; stop on a verified kG = Q hit.",
            "Do not expand a job into D1 slots: Σ√w_i exceeds √W.",
            "C1/C2/Δ2/D1 do not shrink an R2^9 kangaroo interval.",
            "Complements restore the full puzzle; a probe miss is not exclusion.",
        ],
    }


def high_n_loo_hit_rate(pct: float, floor: int = HIGH_N_LOO_FLOOR) -> dict[str, Any]:
    """Share of solved N>=floor keys whose true R2 sits in fused_r2(N) ±pct.

    fused_r2 is the production fit (includes later solved keys). This is a
    retrospective coverage number, not a blinded predictor score.
    """
    hits = 0
    tested = 0
    rows = []
    for p in load_puzzles():
        if not p.private_key or p.number < floor:
            continue
        k = int(p.private_key, 16)
        true_r2 = decompose_full(k).r2
        fused = fused_r2(p.number)
        err = abs(true_r2 - fused) / fused if fused else 1.0
        hit = err <= pct + 1e-15
        tested += 1
        hits += int(hit)
        rows.append({"n": p.number, "true_r2": true_r2, "fused": fused, "error": err, "hit": hit})
    return {
        "floor": floor,
        "tested": tested,
        "hits": hits,
        "hit_rate": (hits / tested) if tested else None,
        "rows": rows,
    }


def export_plan(plan: dict[str, Any], out_dir: Path) -> list[Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pubkey = plan["public_key"]
    paths: list[Path] = []
    for i, job in enumerate(plan["jobs"], start=1):
        path = out_dir / f"{i:02d}_{job['name']}.txt"
        export_kangaroo_interval(job["k_lo"], job["k_hi"], pubkey, path)
        paths.append(path)
    (out_dir / "plan.json").write_text(json.dumps(_jsonable(plan), indent=2) + "\n")
    return paths


def _jsonable(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_jsonable(v) for v in obj]
    if isinstance(obj, float):
        return obj
    if isinstance(obj, int) and obj.bit_length() > 53:
        return hex(obj)
    return obj


def holdout_contains_key(n: int, pct: float = DEFAULT_PCT) -> dict[str, Any]:
    target = get_puzzle(n)
    if not target or not target.private_key or not target.public_key:
        raise ValueError(f"puzzle #{n} needs a known key and public point")
    k = int(target.private_key, 16)
    plan = plan_pubkey_kangaroo(target, pct)
    probe = plan["jobs"][0]
    return {
        "puzzle": n,
        "key_in_probe": probe["k_lo"] <= k <= probe["k_hi"],
        "true_r2": decompose_full(k).r2,
        "probe_r2": [probe["r2_lo"], probe["r2_hi"]],
        "probe_ops_vs_full": probe["ops_vs_full"],
    }
