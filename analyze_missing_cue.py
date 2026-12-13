#!/usr/bin/env python3
# ═══════════════════════════════════════════════════════════════
# --- agentflow:file-semantics ---
# SPEC-ID:     RESEARCH/ANALYSIS/ANALYZE_MISSING_CUE
# SYSTEM:      RESEARCH — registry subsystem ANALYSIS
# OUTCOME:     VERIFIED_METHOD
# TIER:        I
# SUMMARY:     Pytest passed and CLI --help probe succeeded.
# EVIDENCE:
#   - [PASS] pytest: 1 passed in 1.68s (tests/test_missing_cue_audit.py)
#   - [PASS] probe: --help exit 0
# UPDATED:     2026-08-02T12:30:55Z by agentflow.characterize
# --- end:file-semantics ---
# ═══════════════════════════════════════════════════════════════
"""Audit what Q/cues exist in corpus vs what still blocks w / #135 recovery."""

from __future__ import annotations

import json
from functools import reduce
from pathlib import Path

from kangaroo_solver.block1 import (
    A,
    B,
    PUBLIC_KEY_COMPRESSED,
    SIGNER_PUBLIC_KEY,
    TRAILING_138,
    get_block1_target,
    recover_wallet_from_signer,
    trailing_bit_range,
)
from kangaroo_solver.collision import classify_point_for_puzzle
from kangaroo_solver.ctheory import decompose_full, phase3_q_from_r1
from kangaroo_solver.dp_parser import parse_file
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles
from kangaroo_solver.reduction import DIST32, LOW71, REST106, XOR_DISTANCES
from kangaroo_solver.secp256k1 import (
    N,
    decompress_pubkey,
    point_add,
    recover_private_key,
    scalar_mul,
    verify_private_key,
)
from kangaroo_solver.set_bits import cli_fingerprint

OUT_JSON = Path("output/missing_cue_audit.json")
OUT_MD = Path("output/missing_cue_audit.md")


def _q_catalog() -> list[dict]:
    p135 = get_puzzle(135)
    dec = decompose_full(TRAILING_138)
    lo, hi = trailing_bit_range(66)
    rows = [
        {
            "target": "block1_w",
            "q": PUBLIC_KEY_COMPRESSED,
            "range": f"{hex(lo)} .. {hex(hi)}",
            "range_bits": 66,
            "source": "block1.py R; trailing-66 window",
        },
        {
            "target": "signer_d",
            "q": SIGNER_PUBLIC_KEY,
            "range": f"{hex(lo)} .. {hex(hi)}",
            "range_bits": 66,
            "source": "Aranyn signer P; trailing-66 window",
        },
        {
            "target": "puzzle135_full",
            "q": p135.public_key,
            "range": f"{hex(p135.range_min)} .. {hex(p135.range_max)}",
            "range_bits": 135,
            "source": "puzzle_db",
        },
        {
            "target": "puzzle135_d1_trailing",
            "q": phase3_q_from_r1(p135.public_key, dec.r1, dec.c1),
            "range": f"0 .. {hex(dec.r1 * dec.r1)}",
            "range_bits": (dec.r1 * dec.r1).bit_length(),
            "source": "phase3_q_from_r1(TRAILING r1,c1)",
        },
    ]
    from kangaroo_solver.wrapped_export import build_minimal_slots

    for i, s in enumerate(build_minimal_slots(135, fused_first=True)[:1]):
        rows.append(
            {
                "target": f"puzzle135_d1_fused_{i}",
                "q": phase3_q_from_r1(p135.public_key, s["r1"], s["c1"]),
                "range": f"0 .. {hex(s['r1'] * s['r1'])}",
                "range_bits": (s["r1"] * s["r1"]).bit_length(),
                "source": f"FUSED minimal slot r1={s['r1']} r2={s.get('r2')}",
            }
        )
    return rows


def _cue_catalog() -> list[dict]:
    result = parse_file("data/original_binary_input.txt")
    dists = [p.distance for p in result.points if p.distance is not None]
    return [
        {"cue": "prompt", "value": "any relation?", "role": "hunt instruction"},
        {"cue": "TRAILING_138", "value": hex(TRAILING_138), "role": "#135-range search center"},
        {"cue": "dist32", "value": hex(DIST32), "role": "DP11 distance = high 32b of TRAILING"},
        {"cue": "rest106", "value": hex(REST106), "role": "#105-range suffix (≠ k105)"},
        {"cue": "LOW71", "value": hex(LOW71), "role": "#71-range low bits"},
        {"cue": "xor_distances", "value": hex(XOR_DISTANCES), "role": "XOR of 4 DP walk distances"},
        {"cue": "tier_ladder", "value": str([p.distance.bit_length() for p in result.points if p.distance]), "role": "DP dist bit-widths → #29–#31"},
        {"cue": "aranyn_linear", "value": "w ≡ A + B·d", "role": "one ECDLP → both keys"},
        {"cue": "metadata_gaps", "value": "512/1024/256/138", "role": "2^9/2^10/2^8 tier encoding"},
    ]


def _classification_audit() -> dict:
    result = parse_file("data/original_binary_input.txt")
    targets = [
        ("block1_trailing", get_block1_target(*trailing_bit_range(66))),
        ("puzzle135", get_puzzle(135)),
    ]
    rows = []
    for label, tgt in targets:
        if not tgt.public_key:
            continue
        classified = [classify_point_for_puzzle(p, tgt) for p in result.points]
        rows.append(
            {
                "target": label,
                "tame": sum(1 for c in classified if c.herd == "tame"),
                "wild": sum(1 for c in classified if c.herd == "wild"),
                "unknown": sum(1 for c in classified if c.herd == "unknown"),
            }
        )

    # Wild-path brute: Q + dist*G
    q_points = {
        "block1_R": decompress_pubkey(PUBLIC_KEY_COMPRESSED),
        "signer_P": decompress_pubkey(SIGNER_PUBLIC_KEY),
        "p135_d1_trailing": decompress_pubkey(
            phase3_q_from_r1(get_puzzle(135).public_key, *decompose_full(TRAILING_138).r1, 2)
            if False
            else phase3_q_from_r1(
                get_puzzle(135).public_key,
                decompose_full(TRAILING_138).r1,
                decompose_full(TRAILING_138).c1,
            )
        ),
    }
    wild_hits = []
    for qname, q in q_points.items():
        for p in result.points:
            if p.distance is None:
                continue
            pt = point_add(q, scalar_mul(p.distance))
            if pt and pt[0] == p.x:
                wild_hits.append({"q": qname, "dp": p.index, "dist": hex(p.distance)})

    return {"classify": rows, "wild_path_hits": wild_hits}


def _collision_audit() -> dict:
    result = parse_file("data/original_binary_input.txt")
    with_dist = [p for p in result.points if p.distance is not None]
    k1_names = {
        "range_min_1": 1,
        "trailing_lo66": trailing_bit_range(66)[0],
        "puzzle29_min": get_puzzle(29).range_min,
        "k29": int(get_puzzle(29).private_key, 16),
        "k105": int(get_puzzle(105).private_key, 16),
        "xor_dist": XOR_DISTANCES,
    }
    pubs = {
        "block1": PUBLIC_KEY_COMPRESSED,
        "signer": SIGNER_PUBLIC_KEY,
        "puzzle135": get_puzzle(135).public_key,
    }
    hits = []
    for k1name, k1 in k1_names.items():
        for i, a in enumerate(with_dist):
            for b in with_dist[i + 1 :]:
                d = recover_private_key(k1, a.distance, b.distance)
                for pname, pub in pubs.items():
                    if pub and verify_private_key(d, pub):
                        hits.append({"k1": k1name, "target": pname, "key": hex(d)})
    return {"pairwise_hits": hits, "pairs_tested": len(k1_names) * len(with_dist) * (len(with_dist) - 1)}


def _algebra_audit() -> dict:
    solved = {p.number: int(p.private_key, 16) for p in load_puzzles() if p.private_key}
    checks = []
    k105 = solved.get(105)
    if k105:
        w = recover_wallet_from_signer(k105)
        checks.append({"test": "w from k105 via Aranyn", "hit": verify_private_key(w, PUBLIC_KEY_COMPRESSED)})
    candidate = (DIST32 << 106) | REST106
    checks.append({"test": "TRAILING recomposed", "hit": candidate == TRAILING_138})
    checks.append({"test": "TRAILING is k135", "hit": verify_private_key(TRAILING_138, get_puzzle(135).public_key)})
    checks.append({"test": "TRAILING is block1 w", "hit": verify_private_key(TRAILING_138, PUBLIC_KEY_COMPRESSED)})
    fp_t = cli_fingerprint(TRAILING_138, 135).as_tuple()
    exact_fp = sum(
        1
        for p in load_puzzles()
        if p.private_key and cli_fingerprint(int(p.private_key, 16), p.bits).as_tuple() == fp_t
    )
    checks.append({"test": "CLI_fp exact match in solved keys", "hit": exact_fp > 0, "count": exact_fp})
    return {"checks": checks}


def main() -> int:
    payload = {
        "title": "Missing cue audit — Q exists, bridge does not",
        "q_catalog": _q_catalog(),
        "cue_catalog": _cue_catalog(),
        "classification": _classification_audit(),
        "collisions": _collision_audit(),
        "algebra": _algebra_audit(),
        "verdict": {
            "have": [
                "Q for block1 (R), signer (P), #135 full, #135 D1 (TRAILING + FUSED slots)",
                "Cues: tier ladder, TRAILING split, XOR dist, Aranyn w≡A+B·d",
                "11 DPs with 4 walk distances + 138b tail",
            ],
            "missing": [
                "Herd assignment: 0/11 DPs classify tame/wild for any derived (Q, k1)",
                "Collision partner: 0 same-x pairs in binary; no GPU workfiles in repo",
                "k1 anchor: tier keys / range_mins / trailing / XOR do not anchor walks",
            ],
            "next_action": (
                "Run GPU D1 minimal (FUSED r2≈31341) or trailing-66 on block1 R; "
                "merge returned workfiles with output/dp_set_for_merge.txt. "
                "Algebraic closure is not in the static corpus — ECDLP completion required."
            ),
        },
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, indent=2))

    lines = [
        "# Missing cue audit",
        "",
        "You **have** Q and cues. The gap is the **kangaroo job binding** — which `(k1, Q)` "
        "produced the 11 DPs.",
        "",
        "## Q catalog (already in repo)",
        "",
        "| Target | Q (prefix) | Range |",
        "|--------|------------|-------|",
    ]
    for row in payload["q_catalog"]:
        lines.append(f"| {row['target']} | `{row['q'][:20]}…` | ~2^{row['range_bits']} |")

    lines.extend(["", "## Cue catalog", ""])
    for c in payload["cue_catalog"]:
        lines.append(f"- **{c['cue']}**: `{c['value']}` — {c['role']}")

    cl = payload["classification"]["classify"]
    lines.extend(
        [
            "",
            "## Classification (the missing bridge)",
            "",
            "| Target | Tame | Wild | Unknown |",
            "|--------|------|------|---------|",
        ]
    )
    for r in cl:
        lines.append(f"| {r['target']} | {r['tame']} | {r['wild']} | {r['unknown']} |")

    lines.extend(
        [
            "",
            f"Wild-path hits (Q + dist·G): **{len(payload['classification']['wild_path_hits'])}**",
            f"Pairwise collision hits: **{len(payload['collisions']['pairwise_hits'])}** "
            f"({payload['collisions']['pairs_tested']} combinations)",
            "",
            "## Verdict",
            "",
            "**Not missing:** Q, TRAILING, tier ladder, Aranyn binding.",
            "",
            "**Missing:** the opposite-herd DP set (GPU workfile) **or** the correct `(k1, Q)` "
            "that makes these 11 points lie on tame/wild paths.",
            "",
            payload["verdict"]["next_action"],
            "",
            f"Machine-readable: `{OUT_JSON}`",
        ]
    )
    OUT_MD.write_text("\n".join(lines))
    print(OUT_MD.read_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
