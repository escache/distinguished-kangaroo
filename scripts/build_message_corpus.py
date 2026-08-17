"""Build the consolidated puzzle-message corpus document.

Sources:
  output/puzzle160_message_scan.json          (on-chain OP_RETURN messages, scan_puzzle160_messages.py)
  output/signed_bitcoin_message_hits.json     (OSINT signed messages, optional)

Writes output/puzzle_message_corpus.md.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from kangaroo_solver.bit_flip_hunt import hash160_from_priv  # noqa: E402
from kangaroo_solver.puzzle_db import load_puzzles  # noqa: E402

N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
ONCHAIN = ROOT / "output" / "puzzle160_message_scan.json"
OSINT = ROOT / "output" / "signed_bitcoin_message_hits.json"
OUT = ROOT / "output" / "puzzle_message_corpus.md"


def key_material_candidates(blob: bytes) -> dict[str, int]:
    """Every plausible way a payload could encode a private key."""
    cands = {
        "sha256(blob)": int.from_bytes(hashlib.sha256(blob).digest(), "big"),
        "int(blob)": int.from_bytes(blob, "big"),
    }
    for off in range(max(len(blob) - 31, 1)):
        chunk = blob[off : off + 32]
        if len(chunk) == 32:
            cands[f"bytes[{off}:{off + 32}]"] = int.from_bytes(chunk, "big")
            cands[f"sha256(bytes[{off}:])"] = int.from_bytes(
                hashlib.sha256(blob[off:]).digest(), "big"
            )
    if blob:
        cands["dsha256(blob)"] = int.from_bytes(
            hashlib.sha256(hashlib.sha256(blob).digest()).digest(), "big"
        )
    return cands


def scan_key_material(blobs: list[bytes]) -> tuple[int, list[tuple[str, str, int]]]:
    h160map = {bytes.fromhex(p.hash160): p for p in load_puzzles()}
    tried = 0
    hits: list[tuple[str, str, int]] = []
    for blob in blobs:
        for name, k in key_material_candidates(blob).items():
            k %= N
            if not k:
                continue
            tried += 1
            found = h160map.get(hash160_from_priv(k))
            if found:
                hits.append((blob.hex(), name, found.number))
    return tried, hits


def main() -> None:
    scan = json.loads(ONCHAIN.read_text())
    rows = [
        (c["puzzle"], c["address"], o)
        for c in scan["chain_scans"]
        for o in c["op_returns"]
    ]
    rows.sort(key=lambda r: r[0])
    blobs = sorted({bytes.fromhex(o["payload_hex"]) for _, _, o in rows if o["payload_hex"]})
    tried, hits = scan_key_material(blobs)

    lines = [
        "# Puzzle message corpus",
        "",
        "Every message addressed to a Bitcoin puzzle address that we have collected, plus the",
        "key-material verdict for each. Regenerate: `python3 scripts/build_message_corpus.py`.",
        "",
        "## 1. On-chain OP_RETURN messages",
        "",
        f"Source: `output/puzzle160_message_scan.json` "
        f"({scan['summary']['op_return_total']} messages, "
        f"{scan['summary']['op_return_unique_payloads']} unique payloads, "
        f"{scan['summary']['addresses_deep_scanned']} addresses deep-scanned).",
        "",
        "| Puzzle | Address | Text | Payload hex | txid |",
        "|---:|---|---|---|---|",
    ]
    for puzzle, address, o in rows:
        text = (o.get("text") or "").replace("|", "\\|") or "_(non-text)_"
        payload = o["payload_hex"] or "_(empty)_"
        if len(payload) > 64:
            payload = payload[:64] + "…"
        lines.append(
            f"| {puzzle} | `{address}` | {text} | `{payload}` | `{o['txid']}` |"
        )

    lines += [
        "",
        "## 2. OSINT signed messages",
        "",
    ]
    if OSINT.exists():
        osint = json.loads(OSINT.read_text())
        hits_list = osint.get("hits", [])
        lines += [
            f"Source: `output/signed_bitcoin_message_hits.json` ({len(hits_list)} verified hits).",
            "",
            "| Address | Source URL | Message (truncated) |",
            "|---|---|---|",
        ]
        for h in hits_list:
            msg = (h.get("message") or "").replace("|", "\\|").replace("\n", " ")[:120]
            lines.append(f"| `{h.get('address', '')}` | {h.get('url', '')} | {msg} |")
    else:
        lines += [
            "**No corpus collected yet.** `research/scans/search_signed_bitcoin_messages.py` has never",
            "been run, so `output/signed_bitcoin_message_hits.{json,md}` does not exist. Collect with:",
            "",
            "```",
            "python3 research/scans/search_signed_bitcoin_messages.py --out-dir output",
            "```",
        ]

    lines += [
        "",
        "## 3. Key-material verdict",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Payload blobs tested | {len(blobs)} |",
        f"| Derivations tried (raw / windowed / sha256 / dsha256) | {tried} |",
        f"| Puzzle addresses matched | {len(hits)} |",
        "",
    ]
    if hits:
        lines += ["**HITS:**", ""]
        lines += [f"- `{blob[:32]}…` via {name} → puzzle #{num}" for blob, name, num in hits]
    else:
        lines.append(
            "No message payload derives to any of the 160 puzzle addresses. "
            "The messages are commentary/spam, not key material."
        )
    lines.append("")

    OUT.write_text("\n".join(lines))
    print(f"Wrote {OUT} ({len(rows)} on-chain messages, {tried} derivations, {len(hits)} hits)")


if __name__ == "__main__":
    main()
