#!/usr/bin/env python3
"""Compile ctheory_sim sources into one document and sign with puzzle #135 key."""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Sequence

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from kangaroo_solver.secp256k1 import N, mod_inv, scalar_mul, verify_private_key

# Verified puzzle #135 private key (see origin/cursor/puzzle135-solution-c7e2).
K135 = int("6d9392a16883f90903d5f78da57af07eb2", 16)
P135_PUBKEY = "02145d2611c823a396ef6712ce0f712f09b9b4f3135e3e0aa3230fb9b6d08d1e16"
P135_ADDRESS = "16RGFo6hjq9ym6Pj7N5H7L1NR1rVPJyw2v"

AGENT_GLOB = "ctheory-*.md"


def sha256(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def hash256(data: bytes) -> bytes:
    return sha256(sha256(data))


def _compact_size(n: int) -> bytes:
    if n < 0xFD:
        return bytes([n])
    if n <= 0xFFFF:
        return b"\xfd" + n.to_bytes(2, "little")
    if n <= 0xFFFFFFFF:
        return b"\xfe" + n.to_bytes(4, "little")
    return b"\xff" + n.to_bytes(8, "little")


def bitcoin_message_hash(message: str) -> bytes:
    payload = b"\x18Bitcoin Signed Message:\n" + _compact_size(len(message)) + message.encode("utf-8")
    return hash256(payload)


def _rfc6979_nonce(priv: int, message_hash: bytes) -> int:
    x = priv.to_bytes(32, "big")
    v = b"\x01" * 32
    k = b"\x00" * 32
    k = hmac.new(k, v + b"\x00" + x + message_hash, hashlib.sha256).digest()
    v = hmac.new(k, v, hashlib.sha256).digest()
    k = hmac.new(k, v + b"\x01" + x + message_hash, hashlib.sha256).digest()
    v = hmac.new(k, v, hashlib.sha256).digest()
    while True:
        v = hmac.new(k, v, hashlib.sha256).digest()
        candidate = int.from_bytes(v, "big")
        if 1 <= candidate < N:
            return candidate
        k = hmac.new(k, v + b"\x00", hashlib.sha256).digest()
        v = hmac.new(k, v, hashlib.sha256).digest()


def ecdsa_sign(priv: int, message_hash: bytes) -> tuple[int, int]:
    z = int.from_bytes(message_hash, "big") % N
    while True:
        k = _rfc6979_nonce(priv, message_hash)
        point = scalar_mul(k)
        if point is None:
            message_hash = sha256(message_hash + b"\x00")
            continue
        r = point[0] % N
        if r == 0:
            message_hash = sha256(message_hash + b"\x00")
            continue
        s = (mod_inv(k, N) * (z + r * priv)) % N
        if s == 0:
            message_hash = sha256(message_hash + b"\x01")
            continue
        if s > N // 2:
            s = N - s
        return r, s


def ecdsa_verify(pubkey_hex: str, message_hash: bytes, r: int, s: int) -> bool:
    from kangaroo_solver.secp256k1 import decompress_pubkey, point_add

    z = int.from_bytes(message_hash, "big") % N
    q = decompress_pubkey(pubkey_hex)
    s_inv = mod_inv(s, N)
    u1 = (z * s_inv) % N
    u2 = (r * s_inv) % N
    p1 = scalar_mul(u1)
    p2 = scalar_mul(u2, q)
    recovered = point_add(p1, p2)
    if recovered is None:
        return False
    return recovered[0] % N == r


def collect_source_files() -> list[Path]:
    files: list[Path] = []
    pkg = REPO / "ctheory_sim"
    for path in sorted(pkg.rglob("*.py")):
        files.append(path)

    runbook = REPO / "examples" / "ctheory_improve_runbook.json"
    if runbook.is_file():
        files.append(runbook)

    agents_dir = REPO / ".cursor" / "agents"
    if agents_dir.is_dir():
        for path in sorted(agents_dir.glob(AGENT_GLOB)):
            files.append(path)

    return files


def compile_document(files: Sequence[Path]) -> str:
    now = datetime.now(tz=timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    lines = [
        "# ctheory_sim — compiled bundle",
        "",
        f"Generated: {now}",
        "",
        "This document concatenates the `ctheory_sim` package, its agentflow runbook,",
        "and Cursor agent definitions into a single attestable artifact.",
        "",
        "## Table of contents",
        "",
    ]
    for path in files:
        rel = path.relative_to(REPO)
        anchor = str(rel).replace("/", "-").replace(".", "-")
        lines.append(f"- [{rel}](#{anchor})")
    lines.append("")
    lines.append("---")
    lines.append("")

    for path in files:
        rel = path.relative_to(REPO)
        anchor = str(rel).replace("/", "-").replace(".", "-")
        lang = "python" if path.suffix == ".py" else ("json" if path.suffix == ".json" else "markdown")
        lines.append(f"## {rel} {{#{anchor}}}")
        lines.append("")
        lines.append(f"```{lang}")
        lines.append(path.read_text(encoding="utf-8").rstrip())
        lines.append("```")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def sign_document(body: str) -> dict:
    if not verify_private_key(K135, P135_PUBKEY):
        raise SystemExit("puzzle #135 key does not verify against known pubkey")

    doc_hash = hash256(body.encode("utf-8"))
    msg_hash = bitcoin_message_hash(body)
    r, s = ecdsa_sign(K135, msg_hash)

    if not ecdsa_verify(P135_PUBKEY, msg_hash, r, s):
        raise SystemExit("signature self-check failed")

    return {
        "puzzle": 135,
        "address": P135_ADDRESS,
        "pubkey": P135_PUBKEY,
        "algorithm": "bitcoin-message-ecdsa-secp256k1",
        "document_sha256": doc_hash.hex(),
        "message_hash": msg_hash.hex(),
        "r": f"{r:064x}",
        "s": f"{s:064x}",
        "signature_hex": f"{r:064x}{s:064x}",
        "signed_at": datetime.now(tz=timezone.utc).isoformat(),
        "verified": True,
    }


def append_signature_block(body: str, sig: dict) -> str:
    block = [
        "",
        "---",
        "",
        "## ECDSA attestation (puzzle #135)",
        "",
        f"- **Puzzle:** #{sig['puzzle']}",
        f"- **Address:** `{sig['address']}`",
        f"- **Pubkey:** `{sig['pubkey']}`",
        f"- **Algorithm:** {sig['algorithm']}",
        f"- **Document SHA256:** `{sig['document_sha256']}`",
        f"- **Signed at:** {sig['signed_at']}",
        f"- **r:** `{sig['r']}`",
        f"- **s:** `{sig['s']}`",
        "",
        "Verify with:",
        "",
        "```bash",
        "python3 scripts/compile_sign_ctheory_sim.py --verify output/ctheory_sim_compiled.md",
        "python3 scripts/compile_sign_ctheory_sim.py --unpack output/ctheory_sim_compiled.md",
        "```",
        "",
    ]
    return body.rstrip() + "\n" + "\n".join(block)


def split_signed_body(text: str) -> str:
    marker = "\n---\n\n## ECDSA attestation (puzzle #135)"
    if marker not in text:
        raise ValueError("no signature block found")
    return text.split(marker, 1)[0].rstrip() + "\n"


_SECTION_HEADER_RE = re.compile(r"^## (?P<path>.+?) \{#.+?\}$")


def unpack_document(text: str, dest: Path) -> list[Path]:
    """Extract source files from a compiled bundle into ``dest``."""
    body = split_signed_body(text)
    lines = body.splitlines()
    written: list[Path] = []
    i = 0
    while i < len(lines):
        header = _SECTION_HEADER_RE.match(lines[i])
        if not header:
            i += 1
            continue
        rel = header.group("path").strip()
        i += 1
        if i >= len(lines) or lines[i] != "":
            raise ValueError(f"malformed section for {rel}")
        i += 1
        if i >= len(lines) or not lines[i].startswith("```"):
            raise ValueError(f"missing code fence for {rel}")
        i += 1
        chunk: list[str] = []
        while i < len(lines) and lines[i] != "```":
            chunk.append(lines[i])
            i += 1
        if i >= len(lines):
            raise ValueError(f"unclosed code fence for {rel}")
        i += 1  # skip closing ```
        out = dest / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(chunk).rstrip() + "\n", encoding="utf-8")
        written.append(out)
    if not written:
        raise ValueError("no file sections found in bundle")
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=REPO / "output" / "ctheory_sim_compiled.md",
        help="compiled markdown output path",
    )
    parser.add_argument(
        "--signature",
        type=Path,
        default=REPO / "output" / "ctheory_sim_signature.json",
        help="JSON signature sidecar path",
    )
    parser.add_argument("--verify", type=Path, metavar="PATH", help="verify an existing signed document")
    parser.add_argument(
        "--unpack",
        type=Path,
        metavar="PATH",
        help="extract source files from a compiled bundle",
    )
    parser.add_argument(
        "-d",
        "--dest",
        type=Path,
        default=REPO / "output" / "ctheory_sim_unpacked",
        help="destination directory for --unpack (default: output/ctheory_sim_unpacked)",
    )
    args = parser.parse_args(argv)

    if args.unpack:
        text = args.unpack.read_text(encoding="utf-8")
        try:
            files = unpack_document(text, args.dest)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        print(f"Unpacked {len(files)} files → {args.dest}")
        for path in files:
            print(f"  {path.relative_to(args.dest)}")
        return 0

    if args.verify:
        text = args.verify.read_text(encoding="utf-8")
        try:
            body = split_signed_body(text)
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        sig_path = args.verify.with_suffix(".signature.json")
        if not sig_path.is_file():
            sig_path = args.signature if args.signature.is_file() else args.verify.parent / "ctheory_sim_signature.json"
        sig = json.loads(sig_path.read_text(encoding="utf-8"))
        msg_hash = bitcoin_message_hash(body)
        ok = (
            hash256(body.encode("utf-8")).hex() == sig["document_sha256"]
            and ecdsa_verify(sig["pubkey"], msg_hash, int(sig["r"], 16), int(sig["s"], 16))
        )
        print(f"document_sha256: {sig['document_sha256']}")
        print(f"signature valid: {ok}")
        return 0 if ok else 1

    files = collect_source_files()
    body = compile_document(files)
    sig = sign_document(body)
    signed = append_signature_block(body, sig)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(signed, encoding="utf-8")
    args.signature.write_text(json.dumps(sig, indent=2) + "\n", encoding="utf-8")

    print(f"Compiled {len(files)} files → {args.output}")
    print(f"Signature → {args.signature}")
    print(f"document_sha256: {sig['document_sha256']}")
    print(f"pubkey: {sig['pubkey']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
