"""
Relation Bundle (L3) — DP binary + TRAILING split + C-Theory hypothesis.

Evidence packaging for OSINT / chain forensics, not key recovery.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from .bec import trailing_hypothesis
from .block1 import MESSAGE, PUBLIC_KEY_COMPRESSED, R, S, SIGNER_PUBLIC_KEY, Z
from .ctheory import TRAILING_138, decompose_full
from .dp_parser import parse_file
from .puzzle_db import get_puzzle
from .reduction import DIST32, LOW71, REST106, XOR_DISTANCES, candidate_windows
from .secp256k1 import verify_private_key

RB_SCHEMA_VERSION = "1.0.0"


def _file_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_relation_bundle(
    path: Path,
    *,
    puzzle_n: int = 135,
) -> dict[str, Any]:
    """Parse DP binary and emit L3 relation bundle JSON."""
    parsed = parse_file(path)
    trailing_int = int(parsed.trailing_bits, 2) if parsed.trailing_bits else TRAILING_138
    d_trail = decompose_full(trailing_int)
    p135 = get_puzzle(puzzle_n)

    windows = candidate_windows(max_center_bits=80)
    window_payload = [
        {
            "label": w.label,
            "center_hex": hex(w.center),
            "range_min_hex": hex(w.range_min),
            "range_max_hex": hex(w.range_max),
            "width_bits": round(w.bits, 2),
            "source": w.source,
        }
        for w in windows[:24]
    ]

    trailing_verify = False
    if p135 and p135.public_key:
        trailing_verify = verify_private_key(trailing_int, p135.public_key)

    return {
        "schema_version": RB_SCHEMA_VERSION,
        "layer": "L3",
        "source": {
            "path": str(path),
            "sha256": _file_sha256(path),
            "bit_length": len(parsed.bit_string),
        },
        "prompt": "any relation?",
        "dp_points": [
            {
                "index": p.index,
                "x_hex": p.x_hex,
                "bit_offset": p.bit_offset,
                "distance": p.distance,
                "metadata_len": p.metadata_len,
            }
            for p in parsed.points
        ],
        "parse_notes": parsed.notes,
        "trailing": {
            "bits_len": len(parsed.trailing_bits),
            "trailing_hex": hex(trailing_int),
            "dist32_hex": hex(DIST32),
            "rest106_hex": hex(REST106),
            "low71_hex": hex(LOW71),
            "xor_dist_hex": hex(XOR_DISTANCES),
        },
        "ctheory_hypothesis": {
            "decompose_full": d_trail.as_dict(),
            "cli_partial": trailing_hypothesis(puzzle_n)["cli_partial"],
            "hypothesis_fp": trailing_hypothesis(puzzle_n)["hypothesis_fp"],
        },
        "search_windows_sample": window_payload,
        "block1_context": {
            "message": MESSAGE.decode("utf-8"),
            "message_sha256_hex": hex(Z),
            "pubkey_compressed": PUBLIC_KEY_COMPRESSED,
            "signer_pubkey": SIGNER_PUBLIC_KEY,
            "r_hex": hex(R),
            "s_hex": hex(S),
            "z_hex": hex(Z),
        },
        "verify": {
            f"trailing_is_k{puzzle_n}": trailing_verify,
            "tier": "III_falsified" if not trailing_verify else "unexpected_hit",
        },
    }


def export_relation_bundle(
    path: Path,
    out: Path,
    *,
    puzzle_n: int = 135,
) -> dict[str, Any]:
    bundle = build_relation_bundle(path, puzzle_n=puzzle_n)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(bundle, indent=2))
    return bundle
