#!/usr/bin/env python3
"""
Structured candidate bloom → address check.

Generate a large but structured set of candidates for each unknown puzzle
whose previous key is known, using:
  - MSB | / ^ / + prev and mixes
  - sliding mid/frame gaps and mid bytes
  - ORIG slot pattern mapped into n-bit window
  - XOR-delta templates from each known consecutive pair (MSB-relative)
  - low-tail variants (0x31 / prev low bits)

Backtest: same bloom against known consecutive pairs (how often is true key in bloom?).
Then address-check unknowns.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from kangaroo_solver.puzzle_db import load_puzzles
from kangaroo_solver.secp256k1 import N as CURVE_N, compress_pubkey, scalar_mul

_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
ORIG = int("1000000000000000000000000000000380000000000000000000000000000031", 16)
ORIG_SLOTS = [0, 4, 5, 127, 128, 129, 252]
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


def msb_rel_template(d: int, msb: int) -> list[tuple[int, int]]:
    return [(msb - hi, msb - lo) for lo, hi in bit_clusters(d)]


def apply_template(msb: int, tmpl: list[tuple[int, int]]) -> int:
    d = 0
    for d_hi, d_lo in tmpl:
        hi, lo = msb - d_hi, msb - d_lo
        lo, hi = max(0, min(lo, hi)), max(0, max(lo, hi))
        for b in range(lo, min(hi, msb) + 1):
            d |= 1 << b
    return d


def map_orig_slots(n: int) -> int:
    """Scale ORIG slot positions into an n-bit window."""
    msb = n - 1
    v = 0
    for s in ORIG_SLOTS:
        pos = int(round(s * msb / 252))
        v |= 1 << pos
    return v


def candidates_for(n: int, prev: int, templates: list[list[tuple[int, int]]]) -> dict[str, int]:
    msb = n - 1
    bit = 1 << msb
    mask = (1 << n) - 1
    out: dict[str, int] = {}

    def add(label: str, k: int) -> None:
        k &= mask
        # force in-range MSB for puzzle n
        if k.bit_length() != n:
            k = (k & ((1 << msb) - 1)) | bit
        if 0 < k < CURVE_N:
            out[label] = k

    add("msb_plus_prev", bit + prev)
    add("msb_xor_prev", bit ^ prev)
    add("msb_or_prev", bit | prev)
    add("msb_plus_prev_xor31", bit + (prev ^ 0x31))
    add("msb_xor_prev_xor31", bit ^ prev ^ 0x31)
    add("scaled_orig_slots", map_orig_slots(n))
    add("msb_plus_scaled_slots", bit | map_orig_slots(n))
    add("prev_xor_scaled_slots", prev ^ map_orig_slots(n))
    add("bit_xor_scaled_xor_prev", bit ^ map_orig_slots(n) ^ prev)

    for gap in range(0, min(msb, 160) + 1, 1 if msb <= 80 else 2):
        midb = (MID << (msb - gap)) if msb >= gap else 0
        add(f"add_g{gap}", bit + midb + prev)
        add(f"xor_g{gap}", bit ^ midb ^ prev)
        add(f"xor_g{gap}_31", bit ^ midb ^ 0x31)
        add(f"frame_g{gap}_xor_prev", (bit ^ midb) ^ prev)
        if gap > 80 and msb > 100:
            # denser gaps already covered with step 2
            pass

    for mid in (0x01, 0x07, 0x0F, 0x1F, 0x31, 0x38, 0x3F, 0x48, 0x70, 0x7F, 0xFF):
        for gap in (32, 64, 96, 120, 124, 128, msb // 2, max(msb - 6, 0)):
            if msb < gap:
                continue
            midb = mid << (msb - gap)
            add(f"add_m{mid:x}_g{gap}", bit + midb + prev)
            add(f"xor_m{mid:x}_g{gap}", bit ^ midb ^ prev)

    # template deltas from known pairs
    for i, tmpl in enumerate(templates):
        d = apply_template(msb, tmpl)
        add(f"tmpl{i}_xor", prev ^ d)
        add(f"tmpl{i}_or_msb", prev ^ d | bit)

    # low-tail replacements
    for tail in (0x31, 0x11, 0x01, prev & 0x3F, prev & 0xFF):
        body = bit
        add(f"msb_tail_{tail:x}", body + (tail & ((1 << msb) - 1)))
        add(f"msb_xor_tail_{tail:x}", body ^ (tail & ((1 << msb) - 1)))

    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--train-max", type=int, default=60)
    ap.add_argument("--max-templates", type=int, default=40)
    args = ap.parse_args()

    puzzles = {p.number: p for p in load_puzzles()}
    solved = {p.number: int(p.private_key, 16) for p in load_puzzles() if p.private_key}
    pairs = [
        (n, solved[n - 1], solved[n], solved[n] ^ solved[n - 1])
        for n in sorted(solved)
        if n - 1 in solved
    ]
    train = [r for r in pairs if r[0] <= args.train_max]

    templates = []
    for n, prev, act, d in train[: args.max_templates]:
        templates.append(msb_rel_template(d, n - 1))

    # Backtest bloom recall on all known consecutive pairs (leave-one-out templates)
    recall = []
    for n, prev, act, d in pairs:
        # exclude template derived from this same pair
        loo_templates = [
            msb_rel_template(d2, n2 - 1)
            for n2, _, _, d2 in train
            if n2 != n
        ][: args.max_templates]
        cands = candidates_for(n, prev, loo_templates)
        hit_labels = [lab for lab, k in cands.items() if k == act]
        # separate: hit without any templates?
        cands_no_tmpl = candidates_for(n, prev, [])
        hit_no_tmpl = [lab for lab, k in cands_no_tmpl.items() if k == act]
        recall.append({
            "n": n,
            "bloom_size": len(cands),
            "hit": bool(hit_labels),
            "hit_without_templates": bool(hit_no_tmpl),
            "labels": hit_labels,
            "labels_no_tmpl": hit_no_tmpl,
        })
    hit_ns = [r["n"] for r in recall if r["hit"]]
    hit_ns_struct = [r["n"] for r in recall if r["hit_without_templates"]]

    # Unknowns address check
    unknown_results = []
    addr_hits = []
    for n, puz in sorted(puzzles.items()):
        if puz.private_key or n - 1 not in solved:
            continue
        prev = solved[n - 1]
        cands = candidates_for(n, prev, templates)
        matched = []
        for lab, k in cands.items():
            if not (puz.range_min <= k <= puz.range_max):
                continue
            addr = p2pkh(k)
            if addr == puz.address:
                matched.append({"label": lab, "key_hex": f"{k:064x}", "address": addr})
                addr_hits.append(n)
        unknown_results.append({
            "puzzle": n,
            "bloom_size": len(cands),
            "in_range_candidates": sum(
                1 for k in cands.values() if puz.range_min <= k <= puz.range_max
            ),
            "address_matches": matched,
            "target": puz.address,
        })

    # Also verify bloom contains key for #2,#3 etc and report unique label winners
    label_wins = {}
    for r in recall:
        for lab in r["labels"]:
            label_wins[lab] = label_wins.get(lab, 0) + 1

    report = {
        "templates_used": len(templates),
        "known_pairs": len(pairs),
        "bloom_recall_hits": hit_ns,
        "bloom_recall_count": len(hit_ns),
        "bloom_recall_rate": len(hit_ns) / len(pairs),
        "structural_recall_hits": hit_ns_struct,
        "structural_recall_count": len(hit_ns_struct),
        "mean_bloom_size": sum(r["bloom_size"] for r in recall) / len(recall),
        "label_win_counts": dict(sorted(label_wins.items(), key=lambda kv: -kv[1])[:30]),
        "unknowns": unknown_results,
        "unknown_address_hit_puzzles": addr_hits,
        "verdict": (
            f"Leave-one-out bloom recall: {len(hit_ns)}/{len(pairs)}; "
            f"structural (no templates): {len(hit_ns_struct)}/{len(pairs)}. "
            f"Unknown address hits: {len(addr_hits)}."
        ),
    }

    out_j = Path("output/sparse_key_bloom.json")
    out_t = Path("output/sparse_key_bloom.txt")
    out_j.write_text(json.dumps(report, indent=2))

    lines = [
        "STRUCTURED CANDIDATE BLOOM → address check",
        f"templates from train n<= {args.train_max}: {len(templates)}",
        f"mean bloom size: {report['mean_bloom_size']:.0f}",
        f"known consecutive LOO recall: {len(hit_ns)}/{len(pairs)} → {hit_ns}",
        f"structural only (no templates): {len(hit_ns_struct)}/{len(pairs)} → {hit_ns_struct}",
        "",
        "Top winning labels on known keys:",
    ]
    for lab, c in list(report["label_win_counts"].items())[:12]:
        lines.append(f"  {c}×  {lab}")

    lines += ["", "Unknowns:"]
    for u in unknown_results:
        status = "HIT" if u["address_matches"] else "miss"
        lines.append(
            f"  #{u['puzzle']:3d}  bloom={u['bloom_size']}  "
            f"in_range={u['in_range_candidates']}  {status}"
        )
        for m in u["address_matches"]:
            lines.append(f"       {m['label']}  {m['key_hex']}  {m['address']}")

    lines += ["", "VERDICT:", report["verdict"]]
    out_t.write_text("\n".join(lines) + "\n")
    print(out_t.read_text())
    print(f"Wrote {out_j}")
    print(f"Wrote {out_t}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
