#!/usr/bin/env python3
"""
Continue dial-in: learn bit-level structure of consecutive puzzle keys.

1) XOR-delta cluster templates (MSB-relative) extrapolated with n
2) Per-bit predictors: how often act[i] equals a function of prev
3) GF(2)-style single-feature scores (prev bit j, constants, MSB)
4) Search-space reduction estimate if high-confidence bits are fixed
5) Apply best high-confidence bit constraints to unknown gaps and
   address-check any fully-determined candidates
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.secp256k1 import N as CURVE_N, compress_pubkey, scalar_mul

_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
MID = 0x38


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


def bit_clusters(x: int) -> list[tuple[int, int]]:
    bits = [i for i in range(x.bit_length()) if x & (1 << i)]
    if not bits:
        return []
    out = []
    start = prev = bits[0]
    for b in bits[1:]:
        if b == prev + 1:
            prev = b
        else:
            out.append((start, prev))
            start = prev = b
    out.append((start, prev))
    return out


def clusters_msb_relative(d: int, msb: int) -> list[tuple[int, int]]:
    """Each cluster as (dist_hi_from_msb, dist_lo_from_msb)."""
    rel = []
    for lo, hi in bit_clusters(d):
        rel.append((msb - hi, msb - lo))
    return rel


def build_delta_from_template(msb: int, template: list[tuple[int, int]]) -> int:
    d = 0
    for d_hi, d_lo in template:
        hi = msb - d_hi
        lo = msb - d_lo
        if hi < 0 and lo < 0:
            continue
        lo = max(lo, 0)
        hi = max(hi, 0)
        if lo > hi:
            lo, hi = hi, lo
        for b in range(lo, hi + 1):
            if 0 <= b <= msb:
                d |= 1 << b
    return d


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--train-max", type=int, default=40)
    ap.add_argument("--min-conf", type=float, default=0.90)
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

    # -------------------------------------------------------------------------
    # 1) Cluster-template models: use template from puzzle t, apply at n
    # -------------------------------------------------------------------------
    template_scores = []
    for src_n, _, _, src_d in train:
        src_msb = src_n - 1
        tmpl = clusters_msb_relative(src_d, src_msb)
        hits = []
        for n, prev, act, _ in train:
            if n == src_n:
                continue
            pred_d = build_delta_from_template(n - 1, tmpl)
            if (prev ^ pred_d) == act:
                hits.append(n)
        # also score mean hamming on train
        pops = []
        for n, prev, act, _ in train:
            pred_d = build_delta_from_template(n - 1, tmpl)
            pops.append(((prev ^ pred_d) ^ act).bit_count())
        template_scores.append({
            "source_n": src_n,
            "template": tmpl,
            "train_exact_other": len(hits),
            "hits": hits,
            "mean_xor_pop": sum(pops) / len(pops),
        })
    template_scores.sort(key=lambda r: (-r["train_exact_other"], r["mean_xor_pop"]))

    # ORIG-like fixed 3-cluster template: MSB bit, mid 3-bit at gap, low 0x31
    def orig_like_delta(n: int, gap: int) -> int:
        msb = n - 1
        d = 1 << msb
        c = msb - gap
        if c >= 0:
            d |= MID << c
        d |= 0x31
        # as XOR delta from prev we'd use frame not including prev; here delta only
        return d ^ 0  # noqa

    orig_gap_hits = []
    for gap in range(0, 130):
        hits = [
            n for n, prev, act, _ in pairs
            if (prev ^ ((1 << (n - 1)) ^ ((MID << (n - 1 - gap)) if n - 1 >= gap else 0) ^ 0x31)) == act
            or (prev ^ ((1 << (n - 1)) ^ ((MID << (n - 1 - gap)) if n - 1 >= gap else 0))) == act
        ]
        # cleaner:
        hits = []
        for n, prev, act, _ in pairs:
            msb = n - 1
            fr = 1 << msb
            if msb >= gap:
                fr ^= MID << (msb - gap)
            for d in (fr, fr ^ 0x31):
                if (prev ^ d) == act:
                    hits.append(n)
                    break
        if hits:
            orig_gap_hits.append({"gap": gap, "hits": hits, "count": len(hits)})
    orig_gap_hits.sort(key=lambda r: -r["count"])

    # -------------------------------------------------------------------------
    # 2) Per-bit predictors on train (relative to MSB and absolute low bits)
    # -------------------------------------------------------------------------
    # For offset k from MSB (k=0 is MSB), collect act bit vs features
    # Features: constant0, constant1, prev_bit_at_same_abs, prev_bit_at_same_rel,
    #           prev_bit_at_abs-1, xor of prev low bit 0, etc.

    def get_bit(x: int, i: int) -> int:
        return (x >> i) & 1 if i >= 0 else 0

    # Aggregate over train pairs for relative offset k=0..min(msb, 63)
    rel_stats: dict[int, dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    # each entry: list of 1 if predictor matched act bit else 0

    predictors = [
        "const0",
        "const1",
        "prev_same_abs",
        "prev_same_rel",  # bit at (msb_prev - k) — rough
        "prev_abs_minus1",
        "prev_abs_plus1",
        "prev_bit0",
        "prev_bit0_xor_same",
        "not_prev_same_abs",
    ]

    for n, prev, act, _ in train:
        msb = n - 1
        prev_msb = prev.bit_length() - 1
        for k in range(0, min(msb, 64) + 1):
            abs_i = msb - k
            act_b = get_bit(act, abs_i)
            feats = {
                "const0": 0,
                "const1": 1,
                "prev_same_abs": get_bit(prev, abs_i),
                "prev_same_rel": get_bit(prev, prev_msb - k) if prev_msb >= k else 0,
                "prev_abs_minus1": get_bit(prev, abs_i - 1),
                "prev_abs_plus1": get_bit(prev, abs_i + 1),
                "prev_bit0": get_bit(prev, 0),
                "prev_bit0_xor_same": get_bit(prev, 0) ^ get_bit(prev, abs_i),
                "not_prev_same_abs": 1 - get_bit(prev, abs_i),
            }
            for name, val in feats.items():
                rel_stats[k][name].append(1 if val == act_b else 0)

    bit_models = []
    for k, feats in sorted(rel_stats.items()):
        best_name = None
        best_rate = -1.0
        for name, matches in feats.items():
            rate = sum(matches) / len(matches)
            if rate > best_rate:
                best_rate = rate
                best_name = name
        bit_models.append({
            "msb_offset": k,
            "best_predictor": best_name,
            "accuracy": round(best_rate, 4),
            "n_samples": len(next(iter(feats.values()))),
            "beats_random": best_rate >= args.min_conf,
        })

    confident = [b for b in bit_models if b["beats_random"] and b["msb_offset"] > 0]
    # MSB (offset 0) should be const1 with ~100% for in-range keys
    msb_model = next(b for b in bit_models if b["msb_offset"] == 0)

    # Backtest confident bits on test pairs
    test_bit_hits = []
    for n, prev, act, _ in test:
        msb = n - 1
        prev_msb = prev.bit_length() - 1
        ok = 0
        total = 0
        for b in confident:
            k = b["msb_offset"]
            if k > msb:
                continue
            abs_i = msb - k
            act_b = get_bit(act, abs_i)
            name = b["best_predictor"]
            feats = {
                "const0": 0,
                "const1": 1,
                "prev_same_abs": get_bit(prev, abs_i),
                "prev_same_rel": get_bit(prev, prev_msb - k) if prev_msb >= k else 0,
                "prev_abs_minus1": get_bit(prev, abs_i - 1),
                "prev_abs_plus1": get_bit(prev, abs_i + 1),
                "prev_bit0": get_bit(prev, 0),
                "prev_bit0_xor_same": get_bit(prev, 0) ^ get_bit(prev, abs_i),
                "not_prev_same_abs": 1 - get_bit(prev, abs_i),
            }
            pred_b = feats[name]
            total += 1
            if pred_b == act_b:
                ok += 1
        test_bit_hits.append({
            "n": n,
            "confident_bits_checked": total,
            "correct": ok,
            "accuracy": (ok / total) if total else None,
        })

    # -------------------------------------------------------------------------
    # 3) If we freeze MSB + confident bits, estimate free bits left for unknowns
    # -------------------------------------------------------------------------
    unknown_rows = []
    for n, puz in sorted(puzzles.items()):
        if puz.private_key or n - 1 not in solved:
            continue
        prev = solved[n - 1]
        msb = n - 1
        # start with MSB set (range)
        base = 1 << msb
        fixed = {msb: 1}
        for b in confident:
            k = b["msb_offset"]
            if k > msb or k == 0:
                continue
            abs_i = msb - k
            name = b["best_predictor"]
            prev_msb = prev.bit_length() - 1
            feats = {
                "const0": 0,
                "const1": 1,
                "prev_same_abs": get_bit(prev, abs_i),
                "prev_same_rel": get_bit(prev, prev_msb - k) if prev_msb >= k else 0,
                "prev_abs_minus1": get_bit(prev, abs_i - 1),
                "prev_abs_plus1": get_bit(prev, abs_i + 1),
                "prev_bit0": get_bit(prev, 0),
                "prev_bit0_xor_same": get_bit(prev, 0) ^ get_bit(prev, abs_i),
                "not_prev_same_abs": 1 - get_bit(prev, abs_i),
            }
            bit = feats[name]
            fixed[abs_i] = bit
            if bit:
                base |= 1 << abs_i
            else:
                base &= ~(1 << abs_i)
        free_bits = n - len(fixed)  # approx; range is n bits with MSB fixed already counted
        # Actually range has n bits with MSB forced → n-1 free originally
        free_after = (n - 1) - (len(fixed) - 1)
        unknown_rows.append({
            "puzzle": n,
            "fixed_bits": len(fixed),
            "free_bits_after": free_after,
            "reduction_bits": (n - 1) - free_after,
            "partial_key_hex": f"{base:064x}",
            "note": "partial only — not a full key unless free_bits_after==0",
        })

    # Fully determined? (won't happen at 0.90 with few confident bits likely)
    full_candidates = []
    for row in unknown_rows:
        if row["free_bits_after"] == 0:
            pred = int(row["partial_key_hex"], 16)
            puz = puzzles[row["puzzle"]]
            derived = p2pkh(pred)
            full_candidates.append({
                **row,
                "derived_address": derived,
                "target_address": puz.address,
                "address_match": derived == puz.address,
            })

    # Train exact for best cluster template applied to all
    best_tmpl = template_scores[0] if template_scores else None

    report = {
        "train_pairs": len(train),
        "test_pairs": len(test),
        "msb_predictor": msb_model,
        "confident_bit_models": confident,
        "confident_count": len(confident),
        "min_conf": args.min_conf,
        "test_bit_accuracy": test_bit_hits,
        "test_bit_mean_accuracy": (
            sum(r["accuracy"] for r in test_bit_hits if r["accuracy"] is not None)
            / max(1, sum(1 for r in test_bit_hits if r["accuracy"] is not None))
        ),
        "cluster_template_top": template_scores[:8],
        "orig_like_gap_hits_top": orig_gap_hits[:8],
        "unknown_partial_constraints": unknown_rows,
        "fully_determined_candidates": full_candidates,
        "verdict": None,
    }

    # Honest verdict
    te_acc = report["test_bit_mean_accuracy"]
    report["verdict"] = (
        f"MSB is reliably 1 (range). Beyond that, {len(confident)} relative bit "
        f"predictors pass {args.min_conf:.0%} on train; mean accuracy on test="
        f"{te_acc:.3f}. Cluster-template transfer exact hits remain rare. "
        "Use confident bits only as soft kangaroo hints, not as full key derivation."
    )

    out_j = Path("output/sparse_key_bitlearn.json")
    out_t = Path("output/sparse_key_bitlearn.txt")
    out_j.write_text(json.dumps(report, indent=2))

    lines = [
        "BIT-LEARN / cluster extrapolate continue",
        f"train n<= {args.train_max} ({len(train)})  test ({len(test)})  min_conf={args.min_conf}",
        "",
        f"MSB predictor: {msb_model}",
        f"Confident bit predictors (offset>0, acc>={args.min_conf:.0%}): {len(confident)}",
    ]
    for b in confident[:20]:
        lines.append(
            f"  msb-{b['msb_offset']:2d}: {b['best_predictor']:20s}  acc={b['accuracy']}"
        )
    lines += [
        "",
        f"Test mean accuracy on confident bits: {te_acc:.3f}",
        "",
        "Top cluster-template transfers (exact on other train pairs):",
    ]
    for t in template_scores[:5]:
        lines.append(
            f"  src=#{t['source_n']}  exact_other={t['train_exact_other']}  "
            f"hits={t['hits']}  mean_xor_pop={t['mean_xor_pop']:.2f}"
        )
    lines += ["", "ORIG-like frame^prev gap hits (top):"]
    for r in orig_gap_hits[:5]:
        lines.append(f"  gap={r['gap']} count={r['count']} hits={r['hits']}")

    lines += ["", "Unknown gap free-bits after applying confident constraints:"]
    for r in unknown_rows:
        lines.append(
            f"  #{r['puzzle']:3d}  fixed={r['fixed_bits']:2d}  "
            f"free={r['free_bits_after']:3d}  saved={r['reduction_bits']} bits"
        )

    lines += [
        "",
        f"Fully-determined candidates: {len(full_candidates)}",
        "",
        "VERDICT:",
        report["verdict"],
    ]
    out_t.write_text("\n".join(lines) + "\n")
    print(out_t.read_text())
    print(f"Wrote {out_j}")
    print(f"Wrote {out_t}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
