#!/usr/bin/env python3
"""Analyze spent early-50BTC block list for encodings; trace spends for puzzle hex."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import time
import urllib.request
from pathlib import Path

BASE = "https://mempool.space/api"
NEEDLES = {
    "block1_r": "96b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52",
    "block1_pubkey": "0296b538e853519c726a2c91e61ec11600ae1390813a627c66fb8be7947be63c52",
    "signer_pubkey": "03fb92f331409229835e8b30574e5da41cdb5a5f6340f36568d64d0415d67f5733",
    "trailing_138": "677c41c59a37363851bba21a2db1a8eb95",
}


def get_json(url: str):
    req = urllib.request.Request(url, headers={"User-Agent": "spent-encoding/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def analyze_blocks(blocks: list[int], label: str) -> dict:
    diffs = [blocks[i + 1] - blocks[i] for i in range(len(blocks) - 1)]
    packed = b"".join(b.to_bytes(2, "big") for b in blocks)
    g = 0
    for d in diffs:
        g = math.gcd(g, d)
    runs: list[dict] = []
    i = 0
    while i < len(blocks):
        j = i
        while j + 1 < len(blocks) and blocks[j + 1] == blocks[j] + 1:
            j += 1
        if j > i:
            runs.append({"start": blocks[i], "end": blocks[j], "len": j - i + 1})
        i = j + 1
    xor = 0
    for b in blocks:
        xor ^= b
    concat_hex = "".join(format(b, "x") for b in blocks)
    r = int(NEEDLES["block1_r"], 16)
    t = int(NEEDLES["trailing_138"], 16)
    bit_hits_r = [b for b in blocks if b < r.bit_length() and (r >> b) & 1]
    bit_hits_t = [b for b in blocks if b < t.bit_length() and (t >> b) & 1]
    return {
        "label": label,
        "blocks": blocks,
        "diffs": diffs,
        "diff_gcd": g,
        "sum": sum(blocks),
        "xor": xor,
        "ascii_printable": "".join(chr(b) for b in blocks if 32 <= b <= 126),
        "low_byte_ascii": "".join(chr(b & 0xFF) if 32 <= (b & 0xFF) <= 126 else "." for b in blocks),
        "packed_be_sha256": hashlib.sha256(packed).hexdigest(),
        "concat_hex": concat_hex,
        "trail_substr": NEEDLES["trailing_138"] in concat_hex,
        "r_substr": NEEDLES["block1_r"] in concat_hex,
        "consecutive_runs": runs,
        "bit_hits_in_r": bit_hits_r,
        "bit_hits_in_trailing": bit_hits_t,
        "sum_mod135": sum(blocks) % 135,
        "sum_mod138": sum(blocks) % 138,
        "sum_mod71": sum(blocks) % 71,
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("-i", "--input", type=Path, default=Path("output/early_50btc_spent_scan.json"))
    p.add_argument("-o", "--output", type=Path, default=Path("output/early_spent_encoding_trace.json"))
    args = p.parse_args()
    scan = json.loads(args.input.read_text())
    blocks = scan["summary"]["spent_blocks"]
    result = {"encoding": analyze_blocks(blocks, "correct_on_chain")}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2))
    print(json.dumps(result["encoding"], indent=2))


if __name__ == "__main__":
    main()
