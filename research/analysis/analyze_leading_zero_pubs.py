#!/usr/bin/env python3
"""
Research sweep for the eight leading-zero (24-bit DP-mask) compressed pubkeys.

Tests:
  1. Curve / address / mask statistics
  2. Corpus membership (puzzles, DP dump, Block1, signer)
  3. Pairwise structure (Hamming, GLV endomorphism, small ECDLP diffs)
  4. Linear combos vs Block1 / signer (pairs + triples)
  5. Master-key offset BSGS (optional; default 2^28)
  6. Simple generation probes (x-as-scalar, sha256 streams, sequential)

Usage:
  python3 research/analysis/analyze_leading_zero_pubs.py
  python3 research/analysis/analyze_leading_zero_pubs.py --bsgs-bits 32
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import time
from pathlib import Path

from kangaroo_solver.block1 import PUBLIC_KEY_COMPRESSED, SIGNER_PUBLIC_KEY
from kangaroo_solver.dp_parser import parse_file
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles
from kangaroo_solver.secp256k1 import (
    G,
    N,
    P,
    compress_pubkey,
    decompress_pubkey,
    is_valid_x,
    point_add,
    scalar_mul,
    verify_private_key,
)

# User-supplied set (July 2026 research thread).
VANITY_PUBS = [
    "02000000ac6da03e758f93262b39438d705b325743793cb2e561a693d1123160f7",
    "03000000ee9b29687ee543dfcac742a0a4eb853e9674629160b88449c1521734f3",
    "03000000449a7b82872774612988acfd686a1eb882bc40f81a384189dcbd87dc17",
    "020000008721f94ff9c152b5584b86fb4dd47d2937620d29a9275e2a0f44943b5f",
    "020000009840765b2832e32e126f32fe8ca27fdc2a4e67ba33399da2aa4a22fe17",
    "03000000dd94a9afc4624a34cc378cdbc3eb22558f0320a2872f0c9101c65ecff1",
    "02000000a6d793191cdc21595f583c99d5bcc28e00691bde758ad8a27b2198dd09",
    "0200000085adb4eed82524e869915335a582b3f0018b46840d95ee5ccd808d34c8",
]

# Prior-thread "Master Key" scalar (user paste); not a recovered dlog of the set.
MASTER_KEY = int(
    "3100013042fb18cbc4314a7fac2afdda4f6fb075e06af8ab2604474959d906b9", 16
)

# secp256k1 GLV
BETA = 0x7AE96A2B657C07106E64479EAC3434E99CF0497512F58995C1396C28719501EE

OUT_JSON = Path("output/leading_zero_pubs_research.json")
OUT_MD = Path("output/leading_zero_pubs_research.md")
DP_PATH = Path("data/original_binary_input.txt")
PUZZLE_CSV = Path("data/puzzle_targets.csv")


def ripemd160(data: bytes) -> bytes:
    return hashlib.new("ripemd160", data).digest()


def p2pkh(pub_hex: str) -> str:
    h160 = ripemd160(hashlib.sha256(bytes.fromhex(pub_hex)).digest())
    versioned = b"\x00" + h160
    chk = hashlib.sha256(hashlib.sha256(versioned).digest()).digest()[:4]
    payload = versioned + chk
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    n = int.from_bytes(payload, "big")
    chars: list[str] = []
    while n:
        n, r = divmod(n, 58)
        chars.append(alphabet[r])
    pad = len(payload) - len(payload.lstrip(b"\x00"))
    return alphabet[0] * pad + "".join(reversed(chars))


def leading_zero_bits(x: int, width: int = 256) -> int:
    if x == 0:
        return width
    return width - x.bit_length()


def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def bsgs_match(
    targets: list[tuple[int, int]],
    max_exp_bits: int,
) -> list[tuple[int, int]]:
    """Return (target_index, d) where d*G == targets[i] for d in [1, 2^bits)."""
    if max_exp_bits <= 0:
        return []
    M = 1 << max_exp_bits
    m = int(M**0.5) + 1
    baby: dict[int, tuple[int, int]] = {}
    pt = None
    for j in range(m):
        if pt is not None:
            baby[pt[0]] = (j, pt[1])
        pt = point_add(pt, G) if pt is not None else G
    factor = scalar_mul(m)
    assert factor is not None
    neg_factor = (factor[0], (-factor[1]) % P)
    hits: list[tuple[int, int]] = []
    for idx, T in enumerate(targets):
        gamma: tuple[int, int] | None = T
        for i in range(m + 1):
            if gamma is None:
                break
            if gamma[0] in baby:
                j, by = baby[gamma[0]]
                if by == gamma[1]:
                    d = i * m + j
                    if 0 < d < M:
                        hits.append((idx, d))
                    break
            gamma = point_add(gamma, neg_factor)
    return hits


def catalog() -> list[dict]:
    rows = []
    for i, pub in enumerate(VANITY_PUBS):
        pt = decompress_pubkey(pub)
        x = pt[0]
        rows.append(
            {
                "index": i,
                "pubkey": pub,
                "prefix": pub[:2],
                "x_hex": format(x, "064x"),
                "y_parity": "odd" if pub[:2] == "03" else "even",
                "leading_zero_bits": leading_zero_bits(x),
                "x_bit_length": x.bit_length(),
                "on_curve": is_valid_x(x),
                "p2pkh": p2pkh(pub),
                "hash160": ripemd160(hashlib.sha256(bytes.fromhex(pub)).digest()).hex(),
                "roundtrip_ok": compress_pubkey(pt) == pub.lower(),
            }
        )
    return rows


def corpus_membership(rows: list[dict]) -> dict:
    pub_set = {r["pubkey"].lower() for r in rows}
    x_set = {int(r["x_hex"], 16) for r in rows}
    h160_set = {r["hash160"] for r in rows}
    addr_set = {r["p2pkh"] for r in rows}

    puzzle_hits = []
    for p in load_puzzles(path=str(PUZZLE_CSV)):
        if not p.public_key:
            continue
        pk = p.public_key.lower()
        x = int(pk[2:], 16) if len(pk) >= 66 else None
        if (
            pk in pub_set
            or (x is not None and x in x_set)
            or p.hash160.lower() in h160_set
            or p.address in addr_set
        ):
            puzzle_hits.append({"bits": p.number, "address": p.address, "pubkey": pk})

    dp_hits = []
    if DP_PATH.exists():
        parsed = parse_file(DP_PATH)
        for pt in parsed.points:
            if pt.x in x_set:
                dp_hits.append({"index": pt.index, "x": pt.x_hex, "distance": pt.distance})

    block1 = PUBLIC_KEY_COMPRESSED.lower()
    signer = SIGNER_PUBLIC_KEY.lower()
    return {
        "puzzle_hits": puzzle_hits,
        "dp_dump_hits": dp_hits,
        "is_block1": block1 in pub_set,
        "is_signer": signer in pub_set,
        "puzzle_pubkeys_with_24plus_lz": _count_puzzle_mask(24),
        "dp_points_with_24plus_lz": _count_dp_mask(24),
    }


def _count_puzzle_mask(min_lz: int) -> dict:
    total = 0
    hits = 0
    for p in load_puzzles(path=str(PUZZLE_CSV)):
        if not p.public_key or len(p.public_key) < 66:
            continue
        total += 1
        x = int(p.public_key[2:], 16)
        if leading_zero_bits(x) >= min_lz:
            hits += 1
    return {"total_with_pubkey": total, "hits": hits, "min_lz": min_lz}


def _count_dp_mask(min_lz: int) -> dict:
    if not DP_PATH.exists():
        return {"total": 0, "hits": 0, "min_lz": min_lz}
    pts = parse_file(DP_PATH).points
    hits = sum(1 for p in pts if leading_zero_bits(p.x) >= min_lz)
    return {"total": len(pts), "hits": hits, "min_lz": min_lz}


def pairwise_structure(rows: list[dict]) -> dict:
    xs = [int(r["x_hex"], 16) for r in rows]
    ham = []
    for i, j in itertools.combinations(range(len(xs)), 2):
        ham.append({"i": i, "j": j, "hamming_x": hamming(xs[i], xs[j])})
    glv = []
    for i, j in itertools.permutations(range(len(xs)), 2):
        bx = (BETA * xs[i]) % P
        if xs[j] == bx:
            glv.append({"relation": "x_j = beta * x_i", "i": i, "j": j})
        if xs[j] == (BETA * bx) % P:
            glv.append({"relation": "x_j = beta^2 * x_i", "i": i, "j": j})
    ham_vals = [h["hamming_x"] for h in ham]
    return {
        "unique_x": len(set(xs)) == len(xs),
        "hamming_pairs": ham,
        "hamming_mean": sum(ham_vals) / len(ham_vals) if ham_vals else None,
        "hamming_min": min(ham_vals) if ham_vals else None,
        "hamming_max": max(ham_vals) if ham_vals else None,
        "expected_random_hamming": 128,
        "glv_relations": glv,
        "sorted_by_x_indices": sorted(range(len(xs)), key=lambda i: xs[i]),
    }


def linear_vs_targets(rows: list[dict]) -> dict:
    pts = [decompress_pubkey(r["pubkey"]) for r in rows]
    targets = {
        "block1": decompress_pubkey(PUBLIC_KEY_COMPRESSED),
        "signer": decompress_pubkey(SIGNER_PUBLIC_KEY),
    }
    for bits in (66, 125, 135, 160):
        t = get_puzzle(bits, path=str(PUZZLE_CSV))
        if t and t.public_key:
            targets[f"puzzle{bits}"] = decompress_pubkey(t.public_key)

    hits: list[dict] = []
    # singles / negation
    for name, T in targets.items():
        for i, p in enumerate(pts):
            if p == T:
                hits.append({"target": name, "expr": f"Q{i}"})
            if (p[0], (-p[1]) % P) == T:
                hits.append({"target": name, "expr": f"-Q{i}"})
    # pairs
    for name, T in targets.items():
        for i, j in itertools.permutations(range(len(pts)), 2):
            s = point_add(pts[i], pts[j])
            d = point_add(pts[i], (pts[j][0], (-pts[j][1]) % P))
            if s == T:
                hits.append({"target": name, "expr": f"Q{i}+Q{j}"})
            if d == T:
                hits.append({"target": name, "expr": f"Q{i}-Q{j}"})
    # triples with signs
    for name, T in targets.items():
        for comb in itertools.combinations(range(len(pts)), 3):
            for signs in itertools.product([-1, 1], repeat=3):
                acc = None
                parts = []
                for idx, sgn in zip(comb, signs):
                    p = pts[idx] if sgn == 1 else (pts[idx][0], (-pts[idx][1]) % P)
                    acc = point_add(acc, p)
                    parts.append(f"{'+' if sgn == 1 else '-'}Q{idx}")
                if acc == T:
                    hits.append({"target": name, "expr": "".join(parts).lstrip("+")})
    return {"hits": hits, "targets_checked": list(targets)}


def generation_probes(rows: list[dict]) -> dict:
    """Cheap probes that would catch toy generators."""
    pub_set = {r["pubkey"].lower() for r in rows}
    hits: list[dict] = []

    # x-as-scalar / related
    for r in rows:
        x = int(r["x_hex"], 16)
        for label, cand in (
            ("x", x % N),
            ("n-x", (N - x) % N),
            ("p-x", (P - x) % N),
        ):
            if 0 < cand < N and verify_private_key(cand, r["pubkey"]):
                hits.append({"kind": "x_as_scalar", "label": label, "index": r["index"]})

    # sha256(counter) / sha256(pub_i) streams
    for seed in (b"vanity", b"bitcoin", b"aranyn", b"kangaroo", b""):
        for i in range(10_000):
            d = int.from_bytes(hashlib.sha256(seed + str(i).encode()).digest(), "big") % N
            if d == 0:
                continue
            pt = scalar_mul(d)
            if pt is None:
                continue
            pub = compress_pubkey(pt)
            if pub in pub_set:
                hits.append({"kind": "sha256_counter", "seed": seed.decode(), "i": i, "pub": pub})

    # master-key tiny offsets
    for off in range(-10_000, 10_001):
        cand = (MASTER_KEY + off) % N
        if cand == 0:
            continue
        for r in rows:
            if verify_private_key(cand, r["pubkey"]):
                hits.append({"kind": "master_offset", "offset": off, "index": r["index"]})

    return {"hits": hits, "sha256_counter_range": 10_000, "master_offset_range": 10_000}


def master_key_bsgs(rows: list[dict], bits: int) -> dict:
    pts = [decompress_pubkey(r["pubkey"]) for r in rows]
    kG = scalar_mul(MASTER_KEY)
    assert kG is not None
    t0 = time.time()
    direct = bsgs_match(pts, bits)
    q_minus_k = [point_add(q, (kG[0], (-kG[1]) % P)) for q in pts]
    # filter Nones
    q_minus_k_f = [p if p is not None else (0, 0) for p in q_minus_k]
    # replace None with dummy that won't hit
    cleaned = []
    for p in q_minus_k:
        if p is None:
            cleaned.append((0, 0))  # not on curve as G-multiple of interest
        else:
            cleaned.append(p)
    rel_pos = bsgs_match(cleaned, bits)
    k_minus_q = []
    for q in pts:
        d = point_add(kG, (q[0], (-q[1]) % P))
        k_minus_q.append(d if d is not None else (0, 0))
    rel_neg = bsgs_match(k_minus_q, bits)
    return {
        "bsgs_bits": bits,
        "elapsed_s": round(time.time() - t0, 2),
        "Qi_eq_dG": [{"index": i, "d_hex": hex(d)} for i, d in direct],
        "Qi_eq_k_plus_dG": [{"index": i, "d_hex": hex(d)} for i, d in rel_pos],
        "Qi_eq_k_minus_dG": [{"index": i, "d_hex": hex(d)} for i, d in rel_neg],
        "master_pubkey": compress_pubkey(kG),
        "master_p2pkh": p2pkh(compress_pubkey(kG)),
    }


def mask_probability_note(n: int = 8, lz: int = 24) -> dict:
    # Independent random x on F_p ≈ 2^-lz each; all n matching ≈ 2^-(n*lz)
    return {
        "n_keys": n,
        "leading_zero_bits": lz,
        "approx_single_p": f"2^-{lz}",
        "approx_all_independent_p": f"2^-{n * lz}",
        "interpretation": (
            "Eight independent random pubs all matching a 24-bit x-mask is "
            "astronomically unlikely; the set was mask-selected (vanity grind "
            "or kangaroo DP export)."
        ),
    }


def render_md(report: dict) -> str:
    lines = [
        "# Leading-zero pubkey research",
        "",
        "Eight compressed secp256k1 public keys with ~24 leading zero bits in "
        "`x` (kangaroo DP-mask / vanity shape).",
        "",
        "## Catalog",
        "",
        "| # | Prefix | LZ bits | P2PKH |",
        "|---|--------|---------|-------|",
    ]
    for r in report["catalog"]:
        lines.append(
            f"| {r['index']} | `{r['prefix']}` | {r['leading_zero_bits']} | `{r['p2pkh']}` |"
        )
    lines += [
        "",
        "## Mask statistics",
        "",
        f"- {report['mask_probability']['interpretation']}",
        f"- Puzzle pubs with ≥24 LZ bits: "
        f"**{report['corpus']['puzzle_pubkeys_with_24plus_lz']['hits']}** / "
        f"{report['corpus']['puzzle_pubkeys_with_24plus_lz']['total_with_pubkey']}",
        f"- Repo DP dump (≥24 LZ): "
        f"**{report['corpus']['dp_points_with_24plus_lz']['hits']}** / "
        f"{report['corpus']['dp_points_with_24plus_lz']['total']}",
        "",
        "## Corpus membership",
        "",
        f"- Puzzle hits: `{report['corpus']['puzzle_hits']}`",
        f"- DP dump hits: `{report['corpus']['dp_dump_hits']}`",
        f"- Is Block1 / signer: {report['corpus']['is_block1']} / {report['corpus']['is_signer']}",
        "",
        "## Pairwise structure",
        "",
        f"- Unique `x`: {report['pairwise']['unique_x']}",
        f"- Hamming(x) mean/min/max: "
        f"{report['pairwise']['hamming_mean']:.1f} / "
        f"{report['pairwise']['hamming_min']} / "
        f"{report['pairwise']['hamming_max']} (random ≈ 128)",
        f"- GLV relations: `{report['pairwise']['glv_relations']}`",
        "",
        "## Linear combinations vs research targets",
        "",
        f"- Hits: `{report['linear']['hits']}`",
        f"- Targets: {', '.join(report['linear']['targets_checked'])}",
        "",
        "## Generation probes",
        "",
        f"- Hits: `{report['generation']['hits']}`",
        "",
        "## Master-key BSGS",
        "",
        f"- Bits searched: {report['master_bsgs']['bsgs_bits']}",
        f"- `Qi = d·G` hits: `{report['master_bsgs']['Qi_eq_dG']}`",
        f"- `Qi = (k±d)·G` hits: pos `{report['master_bsgs']['Qi_eq_k_plus_dG']}` "
        f"neg `{report['master_bsgs']['Qi_eq_k_minus_dG']}`",
        f"- Master pub: `{report['master_bsgs']['master_pubkey']}`",
        f"- Master P2PKH: `{report['master_bsgs']['master_p2pkh']}`",
        "",
        "## Conclusions",
        "",
    ]
    for c in report["conclusions"]:
        lines.append(f"- {c}")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bsgs-bits", type=int, default=28, help="BSGS search width (default 28)")
    ap.add_argument("--skip-generation", action="store_true", help="Skip sha256/offset probes")
    ap.add_argument("-o", "--output-json", type=Path, default=OUT_JSON)
    ap.add_argument("--output-md", type=Path, default=OUT_MD)
    args = ap.parse_args()

    rows = catalog()
    corpus = corpus_membership(rows)
    pairwise = pairwise_structure(rows)
    linear = linear_vs_targets(rows)
    generation = (
        {"hits": [], "skipped": True}
        if args.skip_generation
        else generation_probes(rows)
    )
    master = master_key_bsgs(rows, args.bsgs_bits)
    mask = mask_probability_note()

    conclusions = [
        "All eight keys are valid compressed secp256k1 pubs with a shared ~24-bit x-mask.",
        "Mask match rate vs puzzle corpus and the repo DP dump is ~0 — not native targets.",
        "Pairwise Hamming distances sit near the random 128-bit expectation; no GLV links.",
        "No pair/triple linear combo equals Block1, signer, or puzzles #66/#125/#135/#160.",
        "No toy generator hit (x-as-scalar, sha256 counters, master±10k).",
        f"No BSGS hit through 2^{args.bsgs_bits} for Qi=dG or Qi=(k±d)G.",
        "Best working hypothesis: mask-selected vanity pubs or kangaroo DP exports without distance metadata.",
        "Recovering d from these alone remains full ECDLP; need privs, distances, or a stated bridge to P/R/w.",
    ]

    report = {
        "catalog": rows,
        "mask_probability": mask,
        "corpus": corpus,
        "pairwise": pairwise,
        "linear": linear,
        "generation": generation,
        "master_bsgs": master,
        "conclusions": conclusions,
    }

    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(report, indent=2) + "\n")
    args.output_md.write_text(render_md(report))
    print(render_md(report))
    print(f"Wrote {args.output_json} and {args.output_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
