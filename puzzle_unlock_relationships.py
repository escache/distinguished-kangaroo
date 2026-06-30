#!/usr/bin/env python3
"""Map puzzle-tier unlocking relationships across binary, Aranyn, and on-chain clues."""

from __future__ import annotations

import json
from functools import reduce
from pathlib import Path

from kangaroo_solver.block1 import PUBLIC_KEY_COMPRESSED, SIGNER_PUBLIC_KEY, TRAILING_138
from kangaroo_solver.dp_parser import KNOWN_X_BIT_POSITIONS, parse_file
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles
from kangaroo_solver.secp256k1 import verify_private_key

OUT_JSON = Path("output/puzzle_unlock_relationships.json")
OUT_MD = Path("output/puzzle_unlock_relationships.md")


def main() -> int:
    result = parse_file("data/original_binary_input.txt")
    bits = result.bit_string
    last = KNOWN_X_BIT_POSITIONS[-1]
    meta_bits = bits[last + 256 :]
    dist32 = int(meta_bits[:32], 2)
    rest106 = int(meta_bits[32:], 2)
    low71 = TRAILING_138 & ((1 << 71) - 1)

    dist_rows = []
    for p in result.points:
        if p.distance is None:
            continue
        n = p.distance.bit_length()
        tier = get_puzzle(n)
        dist_rows.append(
            {
                "dp": p.index,
                "distance": p.distance,
                "distance_hex": hex(p.distance),
                "bit_length": n,
                "puzzle_tier": n,
                "in_puzzle_range": tier.range_min <= p.distance <= tier.range_max,
                "is_puzzle_key": verify_private_key(p.distance, tier.public_key) if tier.public_key else False,
            }
        )

    gaps = []
    for i, pos in enumerate(KNOWN_X_BIT_POSITIONS):
        ms = pos + 256
        me = KNOWN_X_BIT_POSITIONS[i + 1] if i + 1 < len(KNOWN_X_BIT_POSITIONS) else len(bits)
        gap = me - ms
        if gap:
            gap_puzzle = gap.bit_length() - 1 if gap > 0 and (gap & (gap - 1)) == 0 else None
            gaps.append({"dp": i + 1, "metadata_bits": gap, "power_of_two_tier": gap_puzzle})

    range_hits = []
    for n in range(1, 161):
        p = get_puzzle(n)
        hits = []
        if p.range_min <= TRAILING_138 <= p.range_max:
            hits.append("TRAILING_138")
        if p.range_min <= dist32 <= p.range_max:
            hits.append("DP11_distance_32b")
        if p.range_min <= rest106 <= p.range_max:
            hits.append("rest106_suffix")
        if n == 71 and p.range_min <= low71 <= p.range_max:
            hits.append("low71_of_TRAILING")
        if hits:
            range_hits.append({"puzzle": n, "solved": bool(p.private_key), "components": hits})

    numeric_links = [
        {"from": 29, "to": 30, "relation": "consecutive tier (+1)"},
        {"from": 30, "to": 31, "relation": "consecutive tier (+1)"},
        {"from": 29, "to": 31, "relation": "DP11→DP06/08 distance bit-width ladder"},
        {"from": 31, "to": 135, "relation": "gap 104 tiers to TRAILING target"},
        {"from": 71, "to": 64, "relation": "71 − 7 = 64 (weak)"},
        {"from": 71, "to": 135, "relation": "71 + 64 = 135"},
        {"from": 110, "to": 135, "relation": "110 + 25 = 135 (on-chain relay → target)"},
        {"from": 121, "to": 135, "relation": "sum(distance bit-lengths) + 14 = 135"},
        {"from": 138, "to": 135, "relation": "trailing width − 3 = 135"},
        {"from": 105, "to": 135, "relation": "rest106 suffix sits in #105 range; #105 solved"},
    ]

    unlock_chain = [
        {"tier": 29, "role": "DP11 walk distance bit-length", "solved": True, "unlocks": "tier label, not key"},
        {"tier": 30, "role": "DP10 walk distance bit-length", "solved": True, "unlocks": "tier label, not key"},
        {"tier": 31, "role": "DP06/08 walk distance bit-length", "solved": True, "unlocks": "tier label, not key"},
        {"tier": 8, "role": "DP10 metadata gap 256=2^8", "solved": True, "unlocks": "structural (gap encodes 2^n tier)"},
        {"tier": 9, "role": "DP06 metadata gap 512=2^9", "solved": True, "unlocks": "structural"},
        {"tier": 10, "role": "DP08 metadata gap 1024=2^10", "solved": True, "unlocks": "structural"},
        {"tier": 105, "role": "106-bit suffix of TRAILING (rest106)", "solved": True, "unlocks": "numeric range hint only"},
        {"tier": 71, "role": "low 71 bits of TRAILING", "solved": False, "unlocks": "unsolved target overlap"},
        {"tier": 110, "role": "#110 relay OP_RETURN bookend", "solved": True, "unlocks": "trace [X] narrative only"},
        {"tier": 135, "role": "TRAILING_138 center / GPU target", "solved": False, "unlocks": "Block1 w / signer d / #135 key (ECDLP)"},
    ]

    dead = [
        "DP distances are not puzzle private keys (verified for #29–#31)",
        "rest106 is in #105 range but is not k105",
        "TRAILING_138 is in #135 range but is not k135",
        "low71 is in #71 range but is not k71",
        "XOR/sum of solved keys #29–#31, #105, #110 does not yield w or d",
        "No puzzle private key equals Block1 w or signer d (all 160 tested)",
        "DP distances do not combine to w/d via xor/sum",
    ]

    report = {
        "trailing_decomposition": {
            "TRAILING_138": hex(TRAILING_138),
            "dist32": hex(dist32),
            "dist32_equals_DP11_distance": dist32 == dist_rows[-1]["distance"],
            "rest106": hex(rest106),
            "rest106_bits": rest106.bit_length(),
            "recomposed": hex((dist32 << 106) | rest106),
        },
        "distance_tier_ladder": dist_rows,
        "metadata_gaps": gaps,
        "range_overlap_hits": range_hits,
        "numeric_tier_links": numeric_links,
        "unlock_chain": unlock_chain,
        "distance_xor": hex(reduce(lambda a, b: a ^ b, [r["distance"] for r in dist_rows])),
        "distance_bit_sum": sum(r["bit_length"] for r in dist_rows),
        "dead_ends": dead,
        "interpretation": (
            "Puzzle 'unlocking' is tier-labeling, not key reuse. Binary walk distances label #29–#31; "
            "TRAILING = (DP11 distance << 106) | rest106 where rest106 ∈ #105 range and full value ∈ #135 range. "
            "On-chain #110 relay points at [X]=r with tier 110; 110+25=135. Solving #135 or finding w in trailing-66 "
            "window is the practical unlock — lower tiers do not algebraically reveal w/d."
        ),
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2))

    md = [
        "# Puzzle unlocking relationships",
        "",
        "## TRAILING decomposition (confirmed)",
        "",
        "```",
        f"TRAILING_138 = (DP11_distance << 106) | rest106",
        f"  dist32   = {hex(dist32)}  → puzzle #29 tier (DP11)",
        f"  rest106  = {hex(rest106)}  → in puzzle #105 range",
        f"  full     = {hex(TRAILING_138)}  → in puzzle #135 range",
        "```",
        "",
        "## Distance → tier ladder (binary)",
        "",
        "| DP | Distance bits | Puzzle tier | In range | Is key |",
        "|----|---------------|-------------|----------|--------|",
    ]
    for r in dist_rows:
        md.append(
            f"| {r['dp']:02d} | {r['bit_length']} | #{r['puzzle_tier']} | {r['in_puzzle_range']} | {r['is_puzzle_key']} |"
        )
    md.extend(
        [
            "",
            f"Distance bit-lengths sum to **{report['distance_bit_sum']}**; XOR = `{report['distance_xor']}`",
            "",
            "## Metadata gaps (2^n tier encoding)",
            "",
            "| DP | Gap bits | 2^n tier |",
            "|----|----------|----------|",
        ]
    )
    for g in gaps:
        t = f"#{g['power_of_two_tier']}" if g["power_of_two_tier"] else "—"
        md.append(f"| {g['dp']:02d} | {g['metadata_bits']} | {t} |")

    md.extend(["", "## Range overlap map", ""])
    for h in range_hits:
        md.append(f"- **#{h['puzzle']}** ({'solved' if h['solved'] else 'unsolved'}): {', '.join(h['components'])}")

    md.extend(["", "## Numeric tier links", ""])
    for link in numeric_links:
        md.append(f"- #{link['from']} → #{link['to']}: {link['relation']}")

    md.extend(["", "## Unlock chain (what each tier unlocks)", ""])
    for u in unlock_chain:
        md.append(f"- **#{u['tier']}** ({'solved' if u['solved'] else 'OPEN'}): {u['role']} → {u['unlocks']}")

    md.extend(["", "## Dead ends", ""])
    for d in dead:
        md.append(f"- {d}")

    md.extend(["", "## Interpretation", "", report["interpretation"], ""])
    OUT_MD.write_text("\n".join(md))

    print(OUT_MD.read_text())
    print(f"\nWrote {OUT_JSON} and {OUT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
