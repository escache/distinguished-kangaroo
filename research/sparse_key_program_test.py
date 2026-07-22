#!/usr/bin/env python3
"""
Maximal test harness: sparse bit-position program as key generator.

Models n(k) = 2^a(k) + m·2^b(k) + ℓ  and rotations/subsets thereof.
Scores each model on known puzzle keys and emits next-key candidates.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from pathlib import Path

from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles
from kangaroo_solver.secp256k1 import N as CURVE_N, compress_pubkey, scalar_mul

ORIG_HEX = "1000000000000000000000000000000380000000000000000000000000000031"
ORIG = int(ORIG_HEX, 16)
SLOTS = [0, 4, 5, 127, 128, 129, 252]
MID, LOW = 0x38, 0x31
REL_FROM_TOP = [252 - p for p in SLOTS]  # [252, 248, 247, 125, 124, 123, 0]


@dataclass
class PuzzleKey:
    number: int
    bits: int
    lo: int
    hi: int
    key: int | None

    @property
    def solved(self) -> bool:
        return self.key is not None

    def in_range(self, k: int) -> bool:
        return self.lo <= k <= self.hi

    def offset(self, k: int) -> int:
        return k - self.lo


def load_keys() -> list[PuzzleKey]:
    out: list[PuzzleKey] = []
    for p in load_puzzles():
        pk = p.private_key
        key = int(pk, 16) if pk else None
        out.append(PuzzleKey(p.number, p.bits, p.range_min, p.range_max, key))
    return out


@dataclass
class ModelResult:
    name: str
    params: dict
    hits: int = 0
    total: int = 0
    mismatches: list[tuple[int, int, int]] = field(default_factory=list)

    @property
    def rate(self) -> float:
        return self.hits / self.total if self.total else 0.0


def valid_scalar(n: int) -> bool:
    return 0 < n < CURVE_N


def puzzle_or_fail(k: int):
    p = get_puzzle(k)
    if not p:
        return None
    return p


# ---------------------------------------------------------------------------
# Generators
# ---------------------------------------------------------------------------

def gen_nibble_rotate(k: int, **_kw: int) -> int:
    rot = k % 64
    hx = ORIG_HEX[rot:] + ORIG_HEX[:rot]
    return int(hx, 16)


def gen_bit_rotate(k: int, **_kw: int) -> int:
    rot = k % 256
    return ((ORIG >> rot) | (ORIG << (256 - rot))) & ((1 << 256) - 1)


def gen_slot_rotate(k: int, mod: int = 256, **_kw: int) -> int:
    return sum(1 << ((p + k) % mod) for p in SLOTS)


def gen_co_scale(k: int, delta: int = 1, **_kw: int) -> int:
    a = 252 - k * delta
    b = 124 - k * delta
    if a < 0 or b < 0:
        return -1
    return (1 << a) + MID * (1 << b) + LOW


def gen_co_scale_bits(k: int, delta: int = 1, **_kw: int) -> int:
    """Co-scale using puzzle bit-width instead of puzzle index."""
    p = puzzle_or_fail(k)
    if not p:
        return -1
    b = p.bits
    a = b + 128  # preserve 128-bit gap from ORIG (252-124=128)
    if a > 255 or b < 0:
        return -1
    a -= k * delta
    b -= k * delta
    if a < 0 or b < 0:
        return -1
    return (1 << a) + MID * (1 << b) + LOW


def gen_mid_slide(k: int, scale: int = 4, anchor: int = 252, **_kw: int) -> int:
    b = (124 + k * scale) % 253
    return (1 << anchor) + MID * (1 << b) + LOW


def gen_anchor_puzzle_bits(k: int, anchor_off: int = 0, mid: int = MID, low: int = LOW, **_kw: int) -> int:
    p = puzzle_or_fail(k)
    if not p:
        return -1
    a = p.bits - 1 + anchor_off
    b = a - 128
    if a < 0 or b < 0 or a > 255:
        return -1
    return (1 << a) + mid * (1 << b) + low


def gen_offset_sparse(k: int, width_off: int = 0, **_kw: int) -> int:
    p = puzzle_or_fail(k)
    if not p:
        return -1
    width_bits = p.bits + width_off
    if width_bits <= 0:
        return -1
    mask = (1 << width_bits) - 1
    return p.range_min + (ORIG & mask)


def gen_offset_slot_rotate(k: int, **_kw: int) -> int:
    p = puzzle_or_fail(k)
    if not p:
        return -1
    width = p.bits
    val = sum(1 << ((s + k) % width) for s in SLOTS if ((s + k) % width) < width)
    return p.range_min + val


def gen_slots_in_width(k: int, **_kw: int) -> int:
    p = puzzle_or_fail(k)
    if not p:
        return -1
    val = sum(1 << s for s in SLOTS if s < p.bits)
    return p.range_min + val


def gen_scaled_slots(k: int, denom: int = 256, **_kw: int) -> int:
    p = puzzle_or_fail(k)
    if not p:
        return -1
    seen: set[int] = set()
    val = 0
    for s in SLOTS:
        pos = (s * p.bits) // denom
        if pos < p.bits and pos not in seen:
            seen.add(pos)
            val |= 1 << pos
    return p.range_min + val


def gen_rel_slots(k: int, anchor_off: int = 0, **_kw: int) -> int:
    """Map S relative to anchor bits-1+off (same offsets from top as ORIG)."""
    p = puzzle_or_fail(k)
    if not p:
        return -1
    anchor = p.bits - 1 + anchor_off
    val = 0
    for rel in REL_FROM_TOP:
        pos = anchor - rel
        if 0 <= pos < p.bits:
            val |= 1 << pos
    return p.range_min + val


def gen_sparse_or_pattern(k: int, anchor_off: int = 0, **_kw: int) -> int:
    p = puzzle_or_fail(k)
    if not p:
        return -1
    anchor = p.bits - 1 + anchor_off
    if anchor < 0 or anchor >= 256:
        return -1
    val = 1 << anchor
    for rel in REL_FROM_TOP[1:]:  # skip anchor bit itself
        pos = anchor - rel
        if 0 <= pos < p.bits:
            val |= 1 << pos
    return p.range_min + val


def gen_shift_offset(k: int, shift: int = 0, **_kw: int) -> int:
    p = puzzle_or_fail(k)
    if not p:
        return -1
    mask = (1 << p.bits) - 1
    return p.range_min + ((ORIG >> shift) & mask)


def gen_nibble_rot_offset(k: int, **_kw: int) -> int:
    p = puzzle_or_fail(k)
    if not p:
        return -1
    rot = k % 64
    hx = ORIG_HEX[rot:] + ORIG_HEX[:rot]
    val = int(hx, 16)
    mask = (1 << p.bits) - 1
    return p.range_min + (val & mask)


def gen_subset_slots(k: int, **_kw: int) -> int:
    return sum(1 << SLOTS[i] for i in range(min(7, k.bit_length())) if (k >> i) & 1)


def gen_subset_slots_mod(k: int, **_kw: int) -> int:
    bits = ((k * 0x31) ^ (k * 0x38)) & 0x7F
    return sum(1 << SLOTS[i] for i in range(7) if (bits >> i) & 1)


def gen_xor_shift(k: int, **_kw: int) -> int:
    return ((ORIG ^ k) + MID * k + LOW) & ((1 << 256) - 1)


def gen_parametric(k: int, a_off: int, b_off: int, b_mul: int, mid: int = MID, low: int = LOW, **_kw: int) -> int:
    a = 252 + a_off - k
    b = 124 + b_off + k * b_mul
    if a < 0 or b < 0 or a > 255 or b > 255:
        return -1
    return (1 << a) + mid * (1 << b) + low


def gen_double_prev(keys: dict[int, int], k: int) -> int:
    prev = keys.get(k - 1)
    if prev is None:
        return -1
    return prev * 2


def gen_double_prev_plus1(keys: dict[int, int], k: int) -> int:
    prev = keys.get(k - 1)
    if prev is None:
        return -1
    return prev * 2 + 1


def gen_seq_2xoffset_plus_c(keys: dict[int, int], k: int, c: int = 0, **_kw: int) -> int:
    p = puzzle_or_fail(k)
    prev_p = puzzle_or_fail(k - 1)
    prev_key = keys.get(k - 1)
    if not p or not prev_p or prev_key is None:
        return -1
    off = prev_key - prev_p.range_min
    return p.range_min + 2 * off + c


def gen_seq_offset_xor(keys: dict[int, int], k: int, mask: int = LOW, **_kw: int) -> int:
    p = puzzle_or_fail(k)
    prev_p = puzzle_or_fail(k - 1)
    prev_key = keys.get(k - 1)
    if not p or not prev_p or prev_key is None:
        return -1
    off = prev_key - prev_p.range_min
    return p.range_min + (off ^ mask)


def gen_seq_offset_plus_orig_lo(keys: dict[int, int], k: int, **_kw: int) -> int:
    p = puzzle_or_fail(k)
    prev_p = puzzle_or_fail(k - 1)
    prev_key = keys.get(k - 1)
    if not p or not prev_p or prev_key is None:
        return -1
    off = prev_key - prev_p.range_min
    return p.range_min + off + LOW


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------

def eval_model(
    name: str,
    gen,
    puzzles: list[PuzzleKey],
    *,
    params: dict | None = None,
    require_range: bool = True,
    solved_only: bool = True,
) -> ModelResult:
    params = params or {}
    known = {p.number: p.key for p in puzzles if p.key is not None}
    res = ModelResult(name=name, params=params)
    for p in puzzles:
        if solved_only and not p.solved:
            continue
        try:
            if name.startswith("seq_"):
                pred = gen(known, p.number, **params)
            else:
                pred = gen(p.number, **params)
        except Exception:
            pred = -1
        if pred < 0:
            continue
        res.total += 1
        if require_range and not p.in_range(pred):
            res.mismatches.append((p.number, pred, p.key or 0))
            continue
        if pred == p.key:
            res.hits += 1
        else:
            res.mismatches.append((p.number, pred, p.key or 0))
    return res


def predict_next(
    gen,
    next_n: int,
    known: dict[int, int],
    *,
    params: dict | None = None,
    seq: bool = False,
) -> int | None:
    params = params or {}
    try:
        if seq:
            pred = gen(known, next_n, **params)
        else:
            pred = gen(next_n, **params)
    except Exception:
        return None
    if pred < 0 or not valid_scalar(pred):
        return None
    p = get_puzzle(next_n)
    if p and not (p.range_min <= pred <= p.range_max):
        return None
    return pred


def build_model_catalog() -> list[tuple[str, object, dict, bool]]:
    models: list[tuple[str, object, dict, bool]] = []

    models.append(("nibble_rotate_k", gen_nibble_rotate, {}, False))
    models.append(("bit_rotate_k", gen_bit_rotate, {}, False))
    models.append(("slot_rotate_mod256", gen_slot_rotate, {"mod": 256}, False))
    models.append(("subset_slots_lowbits_k", gen_subset_slots, {}, False))
    models.append(("subset_slots_hash_k", gen_subset_slots_mod, {}, False))
    models.append(("xor_shift_k", gen_xor_shift, {}, False))
    models.append(("nibble_rot_offset", gen_nibble_rot_offset, {}, True))

    for delta in range(0, 16):
        models.append((f"co_scale_delta{delta}", gen_co_scale, {"delta": delta}, False))
        models.append((f"co_scale_bits_delta{delta}", gen_co_scale_bits, {"delta": delta}, True))

    for scale in [1, 2, 4, 8, 16, 32, 64, 124]:
        models.append((f"mid_slide_scale{scale}", gen_mid_slide, {"scale": scale}, False))

    for anchor_off in (-2, -1, 0, 1, 2):
        models.append((f"anchor_bits_off{anchor_off}", gen_anchor_puzzle_bits, {"anchor_off": anchor_off}, True))
        models.append((f"rel_slots_off{anchor_off}", gen_rel_slots, {"anchor_off": anchor_off}, True))
        models.append((f"sparse_or_off{anchor_off}", gen_sparse_or_pattern, {"anchor_off": anchor_off}, True))

    for width_off in (-2, -1, 0, 1, 2):
        models.append((f"offset_orig_width_off{width_off}", gen_offset_sparse, {"width_off": width_off}, True))

    models.append(("offset_slot_rotate", gen_offset_slot_rotate, {}, True))
    models.append(("slots_in_width", gen_slots_in_width, {}, True))

    for denom in [128, 200, 256, 300]:
        models.append((f"scaled_slots_d{denom}", gen_scaled_slots, {"denom": denom}, True))

    for shift in range(0, 32):
        models.append((f"shift_offset_s{shift}", gen_shift_offset, {"shift": shift}, True))

    for a_off in range(-4, 5):
        for b_off in range(-4, 5):
            for b_mul in range(-2, 3):
                models.append((
                    f"param_aoff{a_off}_boff{b_off}_bmul{b_mul}",
                    gen_parametric,
                    {"a_off": a_off, "b_off": b_off, "b_mul": b_mul},
                    False,
                ))

    models.append(("seq_double_prev", gen_double_prev, {}, True))
    models.append(("seq_double_prev_plus1", gen_double_prev_plus1, {}, True))
    for c in range(-4, 5):
        models.append((f"seq_2xoffset_plus{c}", gen_seq_2xoffset_plus_c, {"c": c}, True))
    for mask in [0x31, 0x38, 0x49, 0x7F, 0xFF]:
        models.append((f"seq_offset_xor_{mask:x}", gen_seq_offset_xor, {"mask": mask}, True))
    models.append(("seq_offset_plus_orig_lo", gen_seq_offset_plus_orig_lo, {}, True))

    # Brute anchor/mid/low grid (in-range)
    for anchor_off in (-1, 0, 1):
        for mid in [0x01, 0x03, 0x13, 0x31, 0x38, 0x83]:
            for low in [0x01, 0x03, 0x13, 0x31, 0x38]:
                models.append((
                    f"anchor_mid_{mid:x}_low_{low:x}_off{anchor_off}",
                    gen_anchor_puzzle_bits,
                    {"anchor_off": anchor_off, "mid": mid, "low": low},
                    True,
                ))

    return models


def brute_co_scale(puzzles: list[PuzzleKey], min_hits: int = 2) -> list[dict]:
    brute: list[dict] = []
    for delta in range(0, 130):
        for mid in [0x38, 0x31, 0x13, 0x83, 0x01, 0x03]:
            for low in [0x31, 0x38, 0x01, 0x03, 0x13]:
                def mk(d=delta, m=mid, lo=low):
                    def f(k: int) -> int:
                        a = 252 - k * d
                        b = 124 - k * d
                        if a < 0 or b < 0:
                            return -1
                        return (1 << a) + m * (1 << b) + lo
                    return f
                r = eval_model(f"brute_d{delta}_m{mid:x}_l{low:x}", mk(), puzzles,
                               require_range=True, solved_only=True)
                if r.hits >= min_hits:
                    brute.append({
                        "delta": delta, "mid": hex(mid), "low": hex(low),
                        "hits": r.hits, "total": r.total, "rate": r.hits / r.total,
                    })
    brute.sort(key=lambda x: (-x["hits"], -x["rate"]))
    return brute


def collect_predictions(
    results: list[ModelResult],
    models: list[tuple[str, object, dict, bool]],
    known: dict[int, int],
    next_puzzles: list[int],
    *,
    top_n: int,
    min_rate: float = 0.0,
) -> list[dict]:
    predictions: list[dict] = []
    seen: set[tuple[str, int]] = set()
    for r in results:
        if r.rate < min_rate and r.hits == 0:
            continue
        gen = next(g for n, g, p, _ in models if n == r.name)
        seq = r.name.startswith("seq_")
        for next_n in next_puzzles:
            key = (r.name, next_n)
            if key in seen:
                continue
            pred = predict_next(gen, next_n, known, params=r.params, seq=seq)
            if pred is None:
                continue
            seen.add(key)
            predictions.append({
                "model": r.name,
                "params": r.params,
                "hit_rate": round(r.rate, 4),
                "hits": r.hits,
                "total": r.total,
                "next_puzzle": next_n,
                "predicted_key_hex": f"{pred:064x}",
                "predicted_popcount": pred.bit_count(),
                "pubkey": compress_pubkey(scalar_mul(pred)),
            })
    predictions.sort(key=lambda x: (-x["hit_rate"], -x["hits"], x["next_puzzle"], x["model"]))
    return predictions[: top_n * len(next_puzzles)]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--next", type=int, nargs="+", default=[83], help="puzzle number(s) to predict")
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--min-hits", type=int, default=1, help="min hits for next-key candidates")
    args = ap.parse_args()

    puzzles = load_keys()
    known = {p.number: p.key for p in puzzles if p.key is not None}
    models = build_model_catalog()

    results: list[ModelResult] = []
    for name, gen, params, req_range in models:
        r = eval_model(name, gen, puzzles, params=params, require_range=req_range)
        results.append(r)

    results.sort(key=lambda r: (-r.rate, -r.hits, r.name))
    brute = brute_co_scale(puzzles, min_hits=2)

    next_puzzles = args.next
    min_rate = 0.0 if args.min_hits <= 1 else args.min_hits / max(1, len(known))
    predictions = collect_predictions(
        results, models, known, next_puzzles,
        top_n=args.top,
        min_rate=min_rate,
    )

    # Unique predicted keys across top models for primary next puzzle
    primary = next_puzzles[0]
    unique_keys: dict[str, list[str]] = {}
    for p in predictions:
        if p["next_puzzle"] != primary:
            continue
        h = p["predicted_key_hex"]
        unique_keys.setdefault(h, []).append(p["model"])

    report = {
        "orig_hex": ORIG_HEX,
        "slots": SLOTS,
        "rel_from_top": REL_FROM_TOP,
        "solved_count": len(known),
        "tested_models": len(results),
        "top_models": [
            {
                "name": r.name,
                "params": r.params,
                "hits": r.hits,
                "total": r.total,
                "rate": round(r.rate, 4),
                "sample_misses": [
                    {"puzzle": n, "pred": f"{p:#x}", "true": f"{t:#x}"}
                    for n, p, t in r.mismatches[:5]
                ],
            }
            for r in results[: args.top]
        ],
        "models_with_any_hit": sum(1 for r in results if r.hits > 0),
        "best_hit_rate": round(results[0].rate, 4) if results else 0,
        "next_key_candidates": predictions,
        "unique_predictions_puzzle_{}".format(primary): [
            {"key_hex": h, "popcount": int(h, 16).bit_count(), "models": m}
            for h, m in sorted(unique_keys.items(), key=lambda x: -len(x[1]))
        ],
        "brute_co_scale_hits_ge_2": brute[:30],
    }

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("Sparse key program — maximal model sweep")
        print(f"  ORIG: {ORIG_HEX}")
        print(f"  SLOTS: {SLOTS}")
        print(f"  Models tested: {len(results)}")
        print(f"  Models with ≥1 hit: {report['models_with_any_hit']}")
        print(f"\nTop models by hit rate (solved puzzles, in-range where noted):")
        for r in results[: args.top]:
            print(f"  {r.rate:6.1%}  {r.hits:3d}/{r.total:3d}  {r.name}  {r.params}")
        for next_n in next_puzzles:
            print(f"\nNext-key predictions for puzzle #{next_n}:")
            shown = 0
            for p in predictions:
                if p["next_puzzle"] != next_n:
                    continue
                print(f"  [{p['hit_rate']:5.1%} {p['model']}] pop={p['predicted_popcount']}")
                print(f"    key={p['predicted_key_hex']}")
                print(f"    pub={p['pubkey']}")
                shown += 1
                if shown >= args.top:
                    break
        if unique_keys:
            print(f"\nUnique keys for puzzle #{primary} ({len(unique_keys)} distinct):")
            for h, m in sorted(unique_keys.items(), key=lambda x: -len(x[1]))[:12]:
                print(f"  pop={int(h,16).bit_count():3d}  models={len(m):3d}  {h}")
        if brute:
            print(f"\nBrute co-scale with ≥2 hits: {len(brute)} combos")
            for b in brute[:10]:
                print(f"  delta={b['delta']} mid={b['mid']} low={b['low']} → {b['hits']}/{b['total']}")

    out = Path("output/sparse_key_program_test.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2))
    print(f"\nWrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
