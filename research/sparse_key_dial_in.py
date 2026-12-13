#!/usr/bin/env python3
"""
Dial-in refinement for sparse key program models.

Oracle modes (the known-key reference sequence):
  co_scale   — 2^(252-k) + 0x38·2^(124-k) + 0x31  (k=4 is ORIG)
  slot_rotate — set bits at (slot + k) mod 256
  nibble_rotate — 64-nibble rotate of ORIG hex
  bit_rotate — bit-rotate ORIG by k mod 256
  btc        — Bitcoin puzzle private keys (82 solved; different object)

Default: co_scale (the natural program family for the sparse hex).
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, field
from pathlib import Path

from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles
from kangaroo_solver.secp256k1 import N as CURVE_N, compress_pubkey, scalar_mul, verify_private_key

ORIG_HEX = "1000000000000000000000000000000380000000000000000000000000000031"
ORIG = int(ORIG_HEX, 16)
SLOTS = [0, 4, 5, 127, 128, 129, 252]
MID, LOW = 0x38, 0x31
REL_FROM_TOP = [252 - p for p in SLOTS]

# co_scale is valid for k in [0, 124]; ORIG sits at k=4 (and k=132, etc. mod period)
CO_SCALE_MAX_K = 124


@dataclass
class KnownKey:
    index: int
    value: int
    label: str = ""

    @property
    def popcount(self) -> int:
        return self.value.bit_count()


@dataclass
class FitResult:
    name: str
    params: dict
    oracle: str
    hits: int = 0
    total: int = 0
    total_hamming: int = 0
    hit_indices: list[int] = field(default_factory=list)
    per_index: list[dict] = field(default_factory=list)

    @property
    def rate(self) -> float:
        return self.hits / self.total if self.total else 0.0

    @property
    def mean_hamming(self) -> float:
        return self.total_hamming / self.total if self.total else 0.0


# ---------------------------------------------------------------------------
# Oracle loaders
# ---------------------------------------------------------------------------

def load_oracle_co_scale(k_min: int, k_max: int) -> list[KnownKey]:
    out: list[KnownKey] = []
    for k in range(k_min, k_max + 1):
        a, b = 252 - k, 124 - k
        if a < 0 or b < 0:
            continue
        v = (1 << a) + MID * (1 << b) + LOW
        label = "ORIG" if v == ORIG else ""
        out.append(KnownKey(k, v, label))
    return out


def load_oracle_slot_rotate(k_min: int, k_max: int) -> list[KnownKey]:
    out: list[KnownKey] = []
    for k in range(k_min, k_max + 1):
        v = sum(1 << ((p + k) % 256) for p in SLOTS)
        out.append(KnownKey(k, v, "ORIG" if v == ORIG else ""))
    return out


def load_oracle_nibble_rotate(k_min: int, k_max: int) -> list[KnownKey]:
    hx = ORIG_HEX
    out: list[KnownKey] = []
    for k in range(k_min, k_max + 1):
        rot = k % 64
        v = int(hx[rot:] + hx[:rot], 16)
        out.append(KnownKey(k, v, "ORIG" if v == ORIG else ""))
    return out


def load_oracle_bit_rotate(k_min: int, k_max: int) -> list[KnownKey]:
    out: list[KnownKey] = []
    mask = (1 << 256) - 1
    for k in range(k_min, k_max + 1):
        rot = k % 256
        v = ((ORIG >> rot) | (ORIG << (256 - rot))) & mask
        out.append(KnownKey(k, v, "ORIG" if v == ORIG else ""))
    return out


def load_oracle_btc(k_min: int, k_max: int) -> list[KnownKey]:
    out: list[KnownKey] = []
    for p in load_puzzles():
        if not p.private_key or p.number < k_min or p.number > k_max:
            continue
        out.append(KnownKey(p.number, int(p.private_key, 16), f"puzzle#{p.number}"))
    return sorted(out, key=lambda x: x.index)


ORACLES = {
    "co_scale": load_oracle_co_scale,
    "slot_rotate": load_oracle_slot_rotate,
    "nibble_rotate": load_oracle_nibble_rotate,
    "bit_rotate": load_oracle_bit_rotate,
    "btc": load_oracle_btc,
}


# ---------------------------------------------------------------------------
# Generators (predict value at index k)
# ---------------------------------------------------------------------------

def rel_slots_abs(bits: int = 256, anchor_off: int = 0) -> int:
    anchor = bits - 1 + anchor_off
    val = 0
    for rel in REL_FROM_TOP:
        pos = anchor - rel
        if 0 <= pos < bits:
            val |= 1 << pos
    return val


def gen_co_scale(k: int, delta: int = 1, mid: int = MID, low: int = LOW, **_kw: int) -> int:
    a, b = 252 - k * delta, 124 - k * delta
    if a < 0 or b < 0:
        return -1
    return (1 << a) + mid * (1 << b) + low


def gen_co_scale_shift_prev(keys: dict[int, int], k: int, **_kw: int) -> int:
    """Predict k from k-1: co_scale(k) = co_scale(k-1) >> 1."""
    prev = keys.get(k - 1)
    if prev is None or prev <= 0:
        return -1
    return prev >> 1


def gen_slot_rotate(k: int, mod: int = 256, **_kw: int) -> int:
    return sum(1 << ((p + k) % mod) for p in SLOTS)


def gen_nibble_rotate(k: int, **_kw: int) -> int:
    rot = k % 64
    return int(ORIG_HEX[rot:] + ORIG_HEX[:rot], 16)


def gen_bit_rotate(k: int, **_kw: int) -> int:
    rot = k % 256
    return ((ORIG >> rot) | (ORIG << (256 - rot))) & ((1 << 256) - 1)


def gen_combo(k: int, anchor_off: int = 0, xor_k: int = 0, low_w: int = 0, add_c: int = 0, **_kw: int) -> int:
    val = rel_slots_abs(256, anchor_off) ^ (k * xor_k)
    if low_w > 0:
        val |= ORIG & ((1 << low_w) - 1)
    return (val + add_c) & ((1 << 256) - 1)


def gen_shift_prev(keys: dict[int, int], k: int, shift: int = 1, **_kw: int) -> int:
    prev = keys.get(k - 1)
    if prev is None:
        return -1
    return prev >> shift


def gen_double_prev_plus1(keys: dict[int, int], k: int, **_kw: int) -> int:
    prev = keys.get(k - 1)
    if prev is None:
        return -1
    return prev * 2 + 1


# ---------------------------------------------------------------------------
# Evaluation
# ---------------------------------------------------------------------------

def evaluate(
    name: str,
    gen,
    known: list[KnownKey],
    *,
    params: dict | None = None,
    seq: bool = False,
) -> FitResult:
    params = params or {}
    key_map = {k.index: k.value for k in known}
    res = FitResult(name=name, params=params, oracle="")
    res.total = len(known)

    for item in known:
        try:
            if seq:
                pred = gen(key_map, item.index, **params)
            else:
                pred = gen(item.index, **params)
        except Exception:
            pred = -1

        if pred < 0:
            ham = item.value.bit_count()
        else:
            ham = (item.value ^ pred).bit_count()

        res.total_hamming += ham
        match = pred == item.value
        if match:
            res.hits += 1
            res.hit_indices.append(item.index)
        res.per_index.append({
            "index": item.index,
            "label": item.label,
            "true_hex": f"{item.value:064x}",
            "pred_hex": f"{pred:064x}" if pred >= 0 else None,
            "popcount": item.popcount,
            "hamming": ham,
            "match": match,
        })
    return res


def predict_at(gen, k: int, key_map: dict[int, int], params: dict, seq: bool) -> int | None:
    try:
        if seq:
            pred = gen(key_map, k, **params)
        else:
            pred = gen(k, **params)
    except Exception:
        return None
    if pred < 0 or not (0 < pred < CURVE_N):
        return None
    return pred


def hill_climb_combo(known: list[KnownKey], start: dict, *, max_iters: int = 100) -> FitResult:
    cur = dict(start)
    best = evaluate("combo", gen_combo, known, params=cur)

    for _ in range(max_iters):
        improved = False
        for key, lo, hi in [
            ("anchor_off", -8, 8),
            ("xor_k", 0, 255),
            ("low_w", 0, 8),
            ("add_c", -16, 16),
        ]:
            for delta in (-1, 1):
                trial = dict(cur)
                nv = trial[key] + delta
                if nv < lo or nv > hi:
                    continue
                fit = evaluate("combo", gen_combo, known, params=trial)
                if (fit.hits, -fit.total_hamming) > (best.hits, -best.total_hamming):
                    best = fit
                    cur = trial
                    improved = True
                    break
            if improved:
                break
        if not improved:
            break
    best.params = cur
    return best


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--oracle", choices=list(ORACLES), default="co_scale",
                    help="known-key reference sequence (default: co_scale program output)")
    ap.add_argument("--k-min", type=int, default=0)
    ap.add_argument("--k-max", type=int, default=124)
    ap.add_argument("--next", type=int, nargs="+", default=None, help="indices to predict (default: after ORIG)")
    ap.add_argument("--hill", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    known = ORACLES[args.oracle](args.k_min, args.k_max)
    if not known:
        raise SystemExit(f"No known keys for oracle={args.oracle} k=[{args.k_min},{args.k_max}]")

    orig_indices = [k.index for k in known if k.value == ORIG]
    next_indices = args.next
    if next_indices is None:
        anchor = orig_indices[0] if orig_indices else known[-1].index
        next_indices = [anchor + i for i in range(1, 6)]

    key_map = {k.index: k.value for k in known}

    models: list[tuple[str, object, dict, bool]] = [
        ("co_scale_delta1", gen_co_scale, {"delta": 1}, False),
        ("slot_rotate", gen_slot_rotate, {}, False),
        ("nibble_rotate", gen_nibble_rotate, {}, False),
        ("bit_rotate", gen_bit_rotate, {}, False),
        ("co_scale_shift_prev", gen_co_scale_shift_prev, {}, True),
        ("shift_prev_1", gen_shift_prev, {"shift": 1}, True),
        ("double_prev_plus1", gen_double_prev_plus1, {}, True),
    ]

    results: list[FitResult] = []
    for name, gen, params, seq in models:
        r = evaluate(name, gen, known, params=params, seq=seq)
        r.oracle = args.oracle
        results.append(r)

    if args.hill:
        hc = hill_climb_combo(known, {"anchor_off": -3, "xor_k": 55, "low_w": 0, "add_c": 3})
        hc.name = "combo_hill"
        hc.oracle = args.oracle
        results.append(hc)

    results.sort(key=lambda r: (-r.hits, r.mean_hamming))

    predictions: list[dict] = []
    for r in results[:6]:
        seq = r.name.endswith("_prev") or "prev" in r.name
        for nk in next_indices:
            pred = predict_at(
                next(g for n, g, _, _ in models if n == r.name) if r.name != "combo_hill" else gen_combo,
                nk, key_map, r.params, seq,
            )
            if pred is None:
                continue
            predictions.append({
                "model": r.name,
                "params": r.params,
                "hits": r.hits,
                "total": r.total,
                "rate": round(r.rate, 4),
                "index": nk,
                "key_hex": f"{pred:064x}",
                "popcount": pred.bit_count(),
                "pubkey": compress_pubkey(scalar_mul(pred)),
            })

    # BTC cross-check: does prediction fall in puzzle range / verify pubkey?
    for p in predictions[:]:
        pu = get_puzzle(p["index"])
        if not pu:
            continue
        k = int(p["key_hex"], 16)
        p["btc_range"] = pu.range_min <= k <= pu.range_max
        if pu.public_key:
            p["btc_pubkey_match"] = verify_private_key(k, pu.public_key)
        if pu.private_key:
            p["btc_key_match"] = k == int(pu.private_key, 16)

    report = {
        "orig_hex": ORIG_HEX,
        "slots": SLOTS,
        "oracle": args.oracle,
        "oracle_description": {
            "co_scale": "2^(252-k) + 0x38·2^(124-k) + 0x31; ORIG at k=0",
            "slot_rotate": "bits at (slot+k) mod 256; ORIG at k=0",
            "nibble_rotate": "64-nibble rotation of ORIG",
            "bit_rotate": "256-bit rotation of ORIG",
            "btc": "Bitcoin puzzle CSV private keys (different object)",
        }[args.oracle],
        "k_range": [args.k_min, args.k_max],
        "known_count": len(known),
        "orig_at_indices": orig_indices,
        "top_models": [
            {
                "name": r.name,
                "params": r.params,
                "hits": r.hits,
                "total": r.total,
                "rate": round(r.rate, 4),
                "mean_hamming": round(r.mean_hamming, 2),
                "hit_indices": r.hit_indices[:30],
                "sample_misses": [x for x in r.per_index if not x["match"]][:5],
            }
            for r in results[:10]
        ],
        "next_predictions": predictions,
    }

    out = Path("output/sparse_key_dial_in.json")
    out.write_text(json.dumps(report, indent=2))

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print("Sparse key program dial-in")
        print(f"  ORIG: {ORIG_HEX}")
        print(f"  Oracle: {args.oracle} — {report['oracle_description']}")
        print(f"  Known keys: {len(known)} indices [{args.k_min}..{args.k_max}]")
        print(f"  ORIG at k = {orig_indices}")
        print(f"\nTop models vs {args.oracle} sequence:")
        for r in results[:8]:
            print(f"  {r.rate:6.1%}  {r.hits:3d}/{r.total:3d}  ham={r.mean_hamming:.1f}  {r.name}  {r.params}")
        print(f"\nNext-key predictions at k = {next_indices}:")
        for p in predictions[:12]:
            extra = ""
            if "btc_key_match" in p:
                extra = f" btc_match={p['btc_key_match']}"
            elif "btc_range" in p:
                extra = f" in_btc_range={p['btc_range']}"
            print(f"  k={p['index']} [{p['model']}] pop={p['popcount']}{extra}")
            print(f"    {p['key_hex']}")
            print(f"    {p['pubkey']}")
        print(f"\nWrote {out}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
