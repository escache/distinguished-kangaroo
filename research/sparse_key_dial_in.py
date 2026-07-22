#!/usr/bin/env python3
"""
Dial-in refinement for sparse key program models.

Tunes the combo family:
  offset(n) = (rel_slots(bits, anchor_off) XOR (n * xor_k) | orig_low(low_w)) + add_c

Scores exact hits and total Hamming distance; hill-climbs from seed params.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from pathlib import Path

from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles
from kangaroo_solver.secp256k1 import compress_pubkey, scalar_mul

ORIG_HEX = "1000000000000000000000000000000380000000000000000000000000000031"
ORIG = int(ORIG_HEX, 16)
SLOTS = [0, 4, 5, 127, 128, 129, 252]
REL_FROM_TOP = [252 - p for p in SLOTS]

# Seeds from maximal sweep + fine grid
SEEDS = [
    {"anchor_off": -3, "xor_k": 55, "low_w": 0, "add_c": 3, "label": "exact_5hit"},
    {"anchor_off": -3, "xor_k": 80, "low_w": 5, "add_c": 3, "label": "soft_min_ham"},
    {"anchor_off": -1, "xor_k": 0, "low_w": 4, "add_c": 0, "label": "rel_or_orig4"},
    {"anchor_off": -1, "xor_k": 0, "low_w": 0, "add_c": 0, "label": "rel_slots"},
    {"anchor_off": 0, "xor_k": 0, "low_w": 0, "add_c": 0, "width_off": -1, "label": "offset_orig_b-1"},
]


@dataclass
class FitResult:
    params: dict
    hits: int = 0
    total: int = 0
    total_hamming: int = 0
    hit_puzzles: list[int] = field(default_factory=list)
    per_puzzle: list[dict] = field(default_factory=list)

    @property
    def rate(self) -> float:
        return self.hits / self.total if self.total else 0.0

    @property
    def mean_hamming(self) -> float:
        return self.total_hamming / self.total if self.total else 0.0


def rel_slots(bits: int, anchor_off: int = 0) -> int:
    anchor = bits - 1 + anchor_off
    val = 0
    for rel in REL_FROM_TOP:
        pos = anchor - rel
        if 0 <= pos < bits:
            val |= 1 << pos
    return val


def predict_offset(
    n: int,
    bits: int,
    *,
    anchor_off: int = 0,
    xor_k: int = 0,
    low_w: int = 0,
    add_c: int = 0,
    width_off: int | None = None,
) -> int:
    mask = (1 << bits) - 1
    if width_off is not None:
        w = bits + width_off
        if w <= 0:
            return -1
        return ORIG & ((1 << w) - 1)

    val = rel_slots(bits, anchor_off) ^ (n * xor_k)
    if low_w > 0:
        val |= ORIG & ((1 << low_w) - 1)
    return (val + add_c) & mask


def predict_key(n: int, params: dict) -> int | None:
    p = get_puzzle(n)
    if not p:
        return None
    width_off = params.get("width_off")
    if width_off is not None:
        off = predict_offset(n, p.bits, width_off=width_off)
    else:
        off = predict_offset(
            n,
            p.bits,
            anchor_off=params.get("anchor_off", 0),
            xor_k=params.get("xor_k", 0),
            low_w=params.get("low_w", 0),
            add_c=params.get("add_c", 0),
        )
    if off < 0:
        return None
    key = p.range_min + off
    if not (p.range_min <= key <= p.range_max):
        return None
    return key


def evaluate(params: dict, *, min_n: int = 1) -> FitResult:
    solved = [p for p in load_puzzles() if p.private_key and p.number >= min_n]
    res = FitResult(params=dict(params), total=len(solved))

    for p in solved:
        k = int(p.private_key, 16)
        off = k - p.range_min
        if "width_off" in params:
            pred_off = predict_offset(p.number, p.bits, width_off=params["width_off"])
        else:
            pred_off = predict_offset(
                p.number,
                p.bits,
                anchor_off=params.get("anchor_off", 0),
                xor_k=params.get("xor_k", 0),
                low_w=params.get("low_w", 0),
                add_c=params.get("add_c", 0),
            )
        if pred_off < 0:
            ham = off.bit_count()
        else:
            ham = (off ^ pred_off).bit_count()
        res.total_hamming += ham
        match = pred_off == off
        if match:
            res.hits += 1
            res.hit_puzzles.append(p.number)
        res.per_puzzle.append({
            "puzzle": p.number,
            "bits": p.bits,
            "offset_hex": f"{off:x}",
            "pred_hex": f"{pred_off:x}" if pred_off >= 0 else None,
            "hamming": ham,
            "match": match,
        })
    return res


def hill_climb(
    start: dict,
    *,
    max_iters: int = 200,
    min_n: int = 1,
) -> FitResult:
    """Coordinate descent on combo params."""
    if "width_off" in start:
        return evaluate(start, min_n=min_n)

    cur = {k: v for k, v in start.items() if k != "label"}
    best = evaluate(cur, min_n=min_n)

    ranges = {
        "anchor_off": range(-8, 9),
        "xor_k": range(0, 256),
        "low_w": range(0, 9),
        "add_c": range(-16, 17),
    }

    for _ in range(max_iters):
        improved = False
        for key in ("anchor_off", "xor_k", "low_w", "add_c"):
            base = cur[key]
            for delta in (-1, 1):
                trial = dict(cur)
                nv = base + delta
                if key == "xor_k":
                    nv = (nv) % 256
                elif key == "low_w":
                    nv = max(0, min(8, nv))
                elif key == "anchor_off":
                    nv = max(-8, min(8, nv))
                elif key == "add_c":
                    nv = max(-16, min(16, nv))
                if nv == cur[key]:
                    continue
                trial[key] = nv
                fit = evaluate(trial, min_n=min_n)
                if (fit.hits, -fit.total_hamming) > (best.hits, -best.total_hamming):
                    best = fit
                    cur = trial
                    improved = True
                    break
            if improved:
                break
        if not improved:
            break
    best.params["label"] = start.get("label", "hill_climbed")
    return best


def grid_refine(center: dict, *, radius: int = 5, min_n: int = 1) -> FitResult:
    """Small grid around center params."""
    if "width_off" in center:
        best = evaluate(center, min_n=min_n)
        for w in range(center["width_off"] - 2, center["width_off"] + 3):
            fit = evaluate({"width_off": w, "label": center.get("label", "")}, min_n=min_n)
            if (fit.hits, -fit.total_hamming) > (best.hits, -best.total_hamming):
                best = fit
        return best

    best = evaluate(center, min_n=min_n)
    ao0 = center.get("anchor_off", 0)
    xk0 = center.get("xor_k", 0)
    lw0 = center.get("low_w", 0)
    ac0 = center.get("add_c", 0)

    for ao in range(ao0 - radius, ao0 + radius + 1):
        for xk in range(max(0, xk0 - radius), min(256, xk0 + radius + 1)):
            for lw in range(max(0, lw0 - 2), min(9, lw0 + 3)):
                for ac in range(ac0 - radius, ac0 + radius + 1):
                    fit = evaluate({
                        "anchor_off": ao,
                        "xor_k": xk,
                        "low_w": lw,
                        "add_c": ac,
                        "label": center.get("label", ""),
                    }, min_n=min_n)
                    if (fit.hits, -fit.total_hamming) > (best.hits, -best.total_hamming):
                        best = fit
    return best


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--next", type=int, nargs="+", default=[83, 84, 85, 86, 87, 88, 89, 90, 131])
    ap.add_argument("--min-n", type=int, default=1, help="only score puzzles >= this number")
    ap.add_argument("--hill", action="store_true", help="run hill-climb from seeds")
    ap.add_argument("--grid", action="store_true", help="run grid refine around seeds")
    args = ap.parse_args()

    results: list[FitResult] = []

    for seed in SEEDS:
        if args.grid and "width_off" not in seed:
            results.append(grid_refine(seed, radius=8, min_n=args.min_n))
        elif args.hill:
            results.append(hill_climb(seed, min_n=args.min_n))
        else:
            results.append(evaluate(seed, min_n=args.min_n))

    results.sort(key=lambda r: (-r.hits, r.mean_hamming))

    predictions: list[dict] = []
    for r in results[:5]:
        for n in args.next:
            key = predict_key(n, r.params)
            if key is None:
                continue
            predictions.append({
                "model": r.params.get("label", "combo"),
                "params": {k: v for k, v in r.params.items() if k != "label"},
                "hits": r.hits,
                "rate": round(r.rate, 4),
                "mean_hamming": round(r.mean_hamming, 2),
                "puzzle": n,
                "offset_hex": f"{key - get_puzzle(n).range_min:x}",
                "key_hex": f"{key:064x}",
                "popcount": key.bit_count(),
                "pubkey": compress_pubkey(scalar_mul(key)),
            })

    # Deduplicate predictions by key_hex, keep best hit rate
    seen: dict[str, dict] = {}
    for p in sorted(predictions, key=lambda x: (-x["hits"], x["mean_hamming"])):
        h = p["key_hex"]
        if h not in seen:
            seen[h] = p

    report = {
        "orig_hex": ORIG_HEX,
        "slots": SLOTS,
        "min_puzzle": args.min_n,
        "tuned_models": [
            {
                "label": r.params.get("label"),
                "params": {k: v for k, v in r.params.items() if k != "label"},
                "hits": r.hits,
                "total": r.total,
                "rate": round(r.rate, 4),
                "mean_hamming": round(r.mean_hamming, 2),
                "hit_puzzles": r.hit_puzzles,
                "worst_mismatches": sorted(
                    [x for x in r.per_puzzle if not x["match"]],
                    key=lambda x: -x["hamming"],
                )[:8],
                "best_near_misses": sorted(
                    [x for x in r.per_puzzle if not x["match"]],
                    key=lambda x: x["hamming"],
                )[:8],
            }
            for r in results[:8]
        ],
        "unique_next_predictions": list(seen.values()),
    }

    out = Path("output/sparse_key_dial_in.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2))

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("Sparse key dial-in refinement")
        print(f"  ORIG: {ORIG_HEX}")
        print(f"  Scoring puzzles >= #{args.min_n}\n")
        for r in results[:6]:
            label = r.params.get("label", "?")
            p = {k: v for k, v in r.params.items() if k != "label"}
            print(f"  [{label}] hits={r.hits}/{r.total} ({r.rate:.1%})  mean_ham={r.mean_hamming:.1f}")
            print(f"    params={p}")
            print(f"    exact: {r.hit_puzzles}")
        print(f"\nUnique next-key predictions ({len(seen)}):")
        for p in list(seen.values())[:12]:
            print(f"  #{p['puzzle']} [{p['model']}] hits={p['hits']} pop={p['popcount']}")
            print(f"    key={p['key_hex']}")
            print(f"    pub={p['pubkey']}")
        print(f"\nWrote {out}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
