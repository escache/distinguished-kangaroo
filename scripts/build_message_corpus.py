"""Build the consolidated message corpus document.

Sweeps every `output/*.json` scan artifact for human-readable message payloads
(OP_RETURN text, scriptSig ASCII runs, witness ASCII, coinbase tags) plus the
OSINT signed-message hits if that scanner has been run, dedupes them, and tests
every distinct payload as private-key material against all 160 puzzle targets.

Writes output/message_corpus.md.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from kangaroo_solver.bit_flip_hunt import hash160_from_priv, ripemd160  # noqa: E402
from kangaroo_solver.puzzle_db import load_puzzles  # noqa: E402
from kangaroo_solver.secp256k1 import G, compress_pubkey, scalar_mul  # noqa: E402

N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
OUTPUT_DIR = ROOT / "output"
OSINT_HITS = OUTPUT_DIR / "signed_bitcoin_message_hits.json"
OUT = OUTPUT_DIR / "message_corpus.md"

# JSON fields that hold message text, and the fields that hold it as hex.
TEXT_FIELDS = ("payload_utf8", "text", "readable_ascii", "message")
HEX_FIELDS = ("payload_hex", "payload", "value_hex")
CONTEXT_FIELDS = ("txid", "address", "puzzle", "block", "field", "type", "url", "payee")
PRINTABLE = re.compile(r"^[\x20-\x7e\u00a0-\uffff]+$")
MIN_LEN = 4
# Hex runs this long inside message text are candidate private keys, not prose.
EMBEDDED_HEX = re.compile(r"[0-9a-fA-F]{56,64}")
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
MEMPOOL_API = "https://mempool.space/api/address/"


@dataclass
class Message:
    text: str
    payload_hex: str
    context: dict[str, Any]
    sources: set[str] = field(default_factory=set)

    @property
    def key(self) -> str:
        return self.payload_hex or self.text


def _is_message_text(value: Any) -> bool:
    if not isinstance(value, str) or len(value) < MIN_LEN or not PRINTABLE.match(value):
        return False
    # Skip bare identifiers (addresses, hashes) — those are not messages.
    if re.fullmatch(r"[0-9a-fA-F]{16,}", value):
        return False
    if re.fullmatch(r"(bc1|[13])[0-9A-Za-z]{25,62}", value):
        return False
    return " " in value.strip() or value.startswith("#")


def _walk(node: Any) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _walk(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk(v)


def _decode_hex(hx: str) -> str:
    try:
        raw = bytes.fromhex(hx)
    except ValueError:
        return ""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return ""
    return text if PRINTABLE.match(text) else ""


def collect_messages() -> dict[str, Message]:
    found: dict[str, Message] = {}
    for path in sorted(OUTPUT_DIR.glob("*.json")):
        try:
            data = json.loads(path.read_text())
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
        for node in _walk(data):
            text = ""
            for f in TEXT_FIELDS:
                candidate = node.get(f)
                if _is_message_text(candidate):
                    text = candidate
                    break
            payload_hex = ""
            for f in HEX_FIELDS:
                candidate = node.get(f)
                if isinstance(candidate, str) and re.fullmatch(r"[0-9a-fA-F]*", candidate):
                    payload_hex = candidate.lower()
                    break
            if not text and payload_hex:
                text = _decode_hex(payload_hex)
                if len(text) < MIN_LEN:
                    text = ""
            if not text:
                continue
            if not payload_hex:
                payload_hex = text.encode().hex()
            msg = found.setdefault(
                payload_hex,
                Message(text=text, payload_hex=payload_hex, context={}),
            )
            msg.sources.add(path.name)
            for f in CONTEXT_FIELDS:
                if f in node and f not in msg.context and node[f] is not None:
                    msg.context[f] = node[f]
    return found


def key_material_candidates(blob: bytes) -> dict[str, int]:
    """Every plausible way a payload could encode a private key."""
    cands = {
        "int(blob)": int.from_bytes(blob, "big"),
        "sha256(blob)": int.from_bytes(hashlib.sha256(blob).digest(), "big"),
        "dsha256(blob)": int.from_bytes(
            hashlib.sha256(hashlib.sha256(blob).digest()).digest(), "big"
        ),
    }
    for off in range(max(len(blob) - 31, 1)):
        chunk = blob[off : off + 32]
        if len(chunk) == 32:
            cands[f"bytes[{off}:{off + 32}]"] = int.from_bytes(chunk, "big")
            cands[f"sha256(bytes[{off}:])"] = int.from_bytes(
                hashlib.sha256(blob[off:]).digest(), "big"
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


def b58check(payload: bytes) -> str:
    data = payload + hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    n = int.from_bytes(data, "big")
    out = ""
    while n:
        n, r = divmod(n, 58)
        out = B58[r] + out
    return "1" * (len(data) - len(data.lstrip(b"\0"))) + out


def p2pkh_addresses(k: int) -> dict[str, str]:
    point = scalar_mul(k, G)
    if point is None:
        return {}
    x, y = point
    comp = bytes.fromhex(compress_pubkey(point))
    unc = b"\x04" + x.to_bytes(32, "big") + y.to_bytes(32, "big")
    return {
        "compressed": b58check(b"\x00" + ripemd160(hashlib.sha256(comp).digest())),
        "uncompressed": b58check(b"\x00" + ripemd160(hashlib.sha256(unc).digest())),
    }


def address_stats(address: str) -> str:
    """'txs=N received=S sats balance=B sats' from mempool.space, or an error marker."""
    try:
        with urllib.request.urlopen(MEMPOOL_API + address, timeout=30) as resp:
            data = json.loads(resp.read())
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        return f"lookup failed ({exc})"
    chain, pool = data["chain_stats"], data["mempool_stats"]
    balance = (
        chain["funded_txo_sum"]
        - chain["spent_txo_sum"]
        + pool["funded_txo_sum"]
        - pool["spent_txo_sum"]
    )
    return (
        f"txs={chain['tx_count']} received={chain['funded_txo_sum']} sats "
        f"balance={balance} sats"
    )


def embedded_keys(messages: dict[str, Message], check_balances: bool) -> list[dict[str, Any]]:
    """Hex blobs quoted inside message text, spent as private keys."""
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for msg in messages.values():
        for hx in EMBEDDED_HEX.findall(msg.text):
            hx = hx.lower()
            if hx in seen:
                continue
            seen.add(hx)
            k = int(hx, 16) % N
            if not k:
                continue
            for kind, address in p2pkh_addresses(k).items():
                row = {
                    "privkey": hx,
                    "kind": kind,
                    "address": address,
                    "message": msg.text,
                    "stats": "",
                }
                if check_balances:
                    row["stats"] = address_stats(address)
                    time.sleep(2)
                rows.append(row)
    return rows


def _cell(value: Any, limit: int = 90) -> str:
    text = str(value).replace("|", "\\|").replace("\n", " ")
    return text[:limit] + "…" if len(text) > limit else text


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check-balances",
        action="store_true",
        help="look up mempool.space balances for keys embedded in message text",
    )
    args = parser.parse_args()

    messages = collect_messages()
    by_source: dict[str, list[Message]] = {}
    for msg in messages.values():
        for src in msg.sources:
            by_source.setdefault(src, []).append(msg)

    blobs = sorted({bytes.fromhex(m.payload_hex) for m in messages.values() if m.payload_hex})
    tried, hits = scan_key_material(blobs)

    lines = [
        "# Message corpus",
        "",
        "Every human-readable message found by any scan in `output/` — OP_RETURN payloads,",
        "scriptSig/witness ASCII runs, coinbase tags — deduped by payload, with the",
        "key-material verdict for each. Regenerate: `python3 scripts/build_message_corpus.py`.",
        "",
        f"- Distinct messages: **{len(messages)}**",
        f"- Source artifacts: **{len(by_source)}**",
        "",
        "## 1. All messages",
        "",
        "| Message | Puzzle | Address / txid | Payload hex | Found in |",
        "|---|---|---|---|---|",
    ]
    for msg in sorted(messages.values(), key=lambda m: (-len(m.sources), m.text)):
        ctx = msg.context
        where = ctx.get("address") or ctx.get("txid") or ctx.get("url") or ""
        lines.append(
            f"| {_cell(msg.text)} | {ctx.get('puzzle', '')} | `{_cell(where, 64)}` | "
            f"`{_cell(msg.payload_hex, 48)}` | {_cell(', '.join(sorted(msg.sources)), 70)} |"
        )

    lines += ["", "## 2. Messages by source artifact", ""]
    for src in sorted(by_source, key=lambda s: -len(by_source[s])):
        lines.append(f"- `output/{src}` — {len(by_source[src])} message(s)")

    keys = embedded_keys(messages, args.check_balances)
    lines += [
        "",
        "## 3. Private keys quoted inside messages",
        "",
        "Some senders published pixel-art private keys in the message text itself. These are real",
        "spendable keys — but for their own dust addresses, not for any puzzle address.",
        "",
        "| Private key | Form | Address | On-chain |",
        "|---|---|---|---|",
    ]
    for row in keys:
        stats = row["stats"] or "_not checked (`--check-balances`)_"
        lines.append(
            f"| `{row['privkey']}` | {row['kind']} | `{row['address']}` | {stats} |"
        )

    lines += ["", "## 4. OSINT signed messages", ""]
    if OSINT_HITS.exists():
        osint = json.loads(OSINT_HITS.read_text())
        hit_list = osint.get("hits", [])
        lines += [
            f"Source: `output/signed_bitcoin_message_hits.json` ({len(hit_list)} verified hits).",
            "",
            "| Address | Source URL | Message |",
            "|---|---|---|",
        ]
        for h in hit_list:
            lines.append(
                f"| `{h.get('address', '')}` | {_cell(h.get('url', ''), 70)} | "
                f"{_cell(h.get('message', ''))} |"
            )
    else:
        lines += [
            "**Not collected.** `research/scans/search_signed_bitcoin_messages.py` has never been",
            "run, so `output/signed_bitcoin_message_hits.{json,md}` does not exist. Collect with:",
            "",
            "```",
            "python3 research/scans/search_signed_bitcoin_messages.py --out-dir output",
            "```",
        ]

    lines += [
        "",
        "## 5. Key-material verdict",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Payload blobs tested | {len(blobs)} |",
        f"| Derivations tried (raw / 32-byte windows / sha256 / dsha256) | {tried} |",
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
    print(f"Wrote {OUT} ({len(messages)} messages, {tried} derivations, {len(hits)} hits)")


if __name__ == "__main__":
    main()
