#!/usr/bin/env python3
"""
Keep-hunting: learn consecutive XOR deltas from known keys, dial a delta model,
backtest on held-out known keys, then address-check unknowns.

Motivation: prev→key via MSB+mid+prev failed as an exact map, but early
consecutive XOR deltas are low-popcount. If delta(n) is itself a sparse
program (sliding frame / bit pattern), we can still dial it in.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.secp256k1 import N as CURVE_N, compress_pubkey, scalar_mul

_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
MID, TAIL = 0x38, 0x31


def p2pkh(priv: int) -> str | None:
    if not (0 < priv < CURVE_N):
        return None
    pub = compress_pubkey(scalar_mul(priv))
    h160 = hashlib.new("ripemd160", hashlib.sha256(bytes.fromhex(pub)).digest()).digest()
    payload = b"\x00" + h160
    chk = hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    data = payload + chk
    n = int.from_bytes(data, "big")
    out = ""
    while n:
        n, r = divmod(n, 58)
        out = _B58[r] + out
    pad = 0
    for b in data:
        if b == 0:
            pad += 1
        else:
            break
    return ("1" * pad) + out


def clusters(x: int) -> int:
    bits = [i for i in range(x.bit_length()) if x & (1 << i)]
    if not bits:
        return 0
    c = 1
    for i in range(1, len(bits)):
        if bits[i] > bits[i - 1] + 1:
            c += 1
    return c


# --- delta candidate generators (functions of n only, or n+prev) ---

def delta_candidates(n: int, prev: int) -> dict[str, int]:
    msb = n - 1
    out: dict[str, int] = {
        "pow2_msb": 1 << msb,
        "pow2_msb_minus1": 1 << max(msb - 1, 0),
        "msb_xor_prev_low": (1 << msb) ^ (prev & ((1 << msb) - 1)),
        "msb_or_toggle": (1 << msb) | ((1 << msb) - 1 - (prev & ((1 << msb) - 1))),
    }
    # sliding mid frames at gap g
    for gap in (0, 1, 2, 3, 4, 5, 8, 16, 32, 64, 96, 124, 128):
        c = msb - gap
        midb = (MID << c) if c >= 0 else 0
        out[f"frame_g{gap}"] = (1 << msb) ^ midb
        out[f"frame_g{gap}_xor31"] = (1 << msb) ^ midb ^ TAIL
        out[f"frame_g{gap}_xor_prev"] = (1 << msb) ^ midb ^ prev
        out[f"addish_g{gap}"] = (1 << msb) + midb  # as xor-delta approx when no carry overlap
    # low-pattern growth seen in early puzzles
    for k in range(1, min(n, 16)):
        out[f"low_ones_{k}"] = (1 << k) - 1
        out[f"msb_xor_low_ones_{k}"] = (1 << msb) ^ ((1 << k) - 1)
    # prev-dependent sparse: flip MSB into place
    if prev < (1 << msb):
        out["set_msb_only"] = (1 << msb)  # act = prev | msb ⇒ delta = msb if bit clear
        out["msb_plus_via_xor"] = (prev | (1 << msb)) ^ prev
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--train-max", type=int, default=50)
    args = ap.parse_args()

    puzzles = {p.number: p for p in load_puzzles()}
    solved = {p.number: int(p.private_key, 16) for p in load_puzzles() if p.private_key}
    pairs = [
        (n, solved[n - 1], solved[n], solved[n] ^ solved[n - 1])
        for n in sorted(solved)
        if n - 1 in solved
    ]

    train = [r for r in pairs if r[0] <= args.train_max]
    test = [r for r in pairs if r[0] > args.train_max]

    # Score each named delta model by exact matches on train
    names = set()
    for n, prev, _, _ in train:
        names.update(delta_candidates(n, prev).keys())

    scores: dict[str, dict] = {}
    for name in sorted(names):
        hits_tr = []
        hits_te = []
        xor_pops = []
        for n, prev, act, true_d in train:
            cands = delta_candidates(n, prev)
            if name not in cands:
                continue
            pred_d = cands[name]
            pred = prev ^ pred_d
            if pred == act:
                hits_tr.append(n)
            xor_pops.append((pred ^ act).bit_count())
        for n, prev, act, true_d in test:
            cands = delta_candidates(n, prev)
            if name not in cands:
                continue
            pred = prev ^ cands[name]
            if pred == act:
                hits_te.append(n)
        scores[name] = {
            "train_exact": len(hits_tr),
            "train_hits": hits_tr,
            "test_exact": len(hits_te),
            "test_hits": hits_te,
            "train_mean_xor_pop": (sum(xor_pops) / len(xor_pops)) if xor_pops else None,
        }

    ranked = sorted(
        scores.items(),
        key=lambda kv: (-kv[1]["train_exact"], kv[1]["train_mean_xor_pop"] or 999),
    )

    # Empirical delta table (ground truth) for inspection
    delta_table = []
    for n, prev, act, d in pairs:
        delta_table.append({
            "n": n,
            "prev": f"{prev:x}",
            "act": f"{act:x}",
            "delta_xor": f"{d:x}",
            "delta_pop": d.bit_count(),
            "delta_clusters": clusters(d),
            "delta_bits": [i for i in range(d.bit_length()) if d & (1 << i)][:32],
        })

    # Popcount histogram
    pop_hist = Counter(r["delta_pop"] for r in delta_table)

    # Best model → unknowns address check (and also try top 5 models)
    unknown_ns = [
        n for n, p in sorted(puzzles.items())
        if not p.private_key and (n - 1) in solved
    ]
    generated = []
    for name, sc in ranked[:5]:
        for n in unknown_ns:
            prev = solved[n - 1]
            cands = delta_candidates(n, prev)
            if name not in cands:
                continue
            pred = prev ^ cands[name]
            if not (0 < pred < CURVE_N):
                continue
            puz = puzzles[n]
            derived = p2pkh(pred)
            generated.append({
                "model": name,
                "puzzle": n,
                "key_hex": f"{pred:064x}",
                "in_range": puz.range_min <= pred <= puz.range_max,
                "derived_address": derived,
                "target_address": puz.address,
                "address_match": derived == puz.address,
            })

    # Self-check: can ANY candidate name hit each train pair? (coverage)
    coverage = []
    for n, prev, act, d in train:
        cands = delta_candidates(n, prev)
        hit_names = [nm for nm, val in cands.items() if (prev ^ val) == act]
        coverage.append({"n": n, "hit_by": hit_names})

    covered = sum(1 for c in coverage if c["hit_by"])
    report = {
        "idea": "model xor-delta(n,prev), key=prev^delta; dial against known pairs",
        "train_pairs": len(train),
        "test_pairs": len(test),
        "models": len(scores),
        "top_models": [
            {"name": n, **sc} for n, sc in ranked[:15]
        ],
        "train_pairs_hit_by_some_candidate": {
            "count": covered,
            "of": len(train),
            "detail": [c for c in coverage if c["hit_by"]],
        },
        "delta_pop_histogram": dict(sorted(pop_hist.items())),
        "delta_table_head": delta_table[:12],
        "delta_table_tail": delta_table[-6:],
        "generated_top_models": generated,
        "address_hits": sum(1 for g in generated if g["address_match"]),
        "fingerprint": {
            "low6_eq_0x31": [n for n, k in solved.items() if (k & 0x3F) == 0x31],
            "note": "#6 and #70 share low6=0x31 with ORIG tail",
        },
    }

    out_j = Path("output/sparse_key_delta_hunt.json")
    out_t = Path("output/sparse_key_delta_hunt.txt")
    out_j.write_text(json.dumps(report, indent=2))

    lines = [
        "DELTA HUNT — key(n) = key(n-1) XOR delta(n)",
        f"train n<= {args.train_max} ({len(train)} pairs)  test ({len(test)})",
        f"candidate models: {len(scores)}",
        f"train pairs explained by SOME candidate: {covered}/{len(train)}",
        "",
        "=== TOP delta models by train exact ===",
    ]
    for i, (name, sc) in enumerate(ranked[:12], 1):
        lines.append(
            f"{i:2d}. {name:28s}  train={sc['train_exact']}/{len(train)} "
            f"hits={sc['train_hits']}  test={sc['test_exact']}  "
            f"mean_xor_pop={sc['train_mean_xor_pop']:.2f}"
        )

    lines += [
        "",
        "Ground-truth XOR deltas (head):",
    ]
    for r in delta_table[:10]:
        lines.append(
            f"  n={r['n']:3d}  pop={r['delta_pop']:2d}  clusters={r['delta_clusters']}  "
            f"Δ={r['delta_xor']}"
        )

    addr_hits = sum(1 for g in generated if g["address_match"])
    lines += [
        "",
        f"Top-5 models × unknowns: address_match={addr_hits}/{len(generated)}",
        f"Fingerprint low6==0x31: {report['fingerprint']['low6_eq_0x31']}",
        "",
        "Next levers if still weak: learn delta bitmasks from early n and",
        "extrapolate bit-cluster positions as n grows (not fixed mid=0x38).",
    ]
    out_t.write_text("\n".join(lines) + "\n")
    print(out_t.read_text())
    print(f"Wrote {out_j}")
    print(f"Wrote {out_t}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
