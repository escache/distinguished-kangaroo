#!/usr/bin/env python3
"""Convert a Loyce address/hash160 dump to sorted packed hash160 records."""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"


def b58decode(value: str) -> bytes:
    n = 0
    for char in value:
        n = n * 58 + ALPHABET.index(char)
    raw = n.to_bytes((n.bit_length() + 7) // 8, "big") if n else b""
    raw = b"\0" * (len(value) - len(value.lstrip("1"))) + raw
    if len(raw) < 5:
        raise ValueError("short base58check value")
    body, checksum = raw[:-4], raw[-4:]
    if hashlib.sha256(hashlib.sha256(body).digest()).digest()[:4] != checksum:
        raise ValueError("invalid base58check checksum")
    return body


def _polymod(values: list[int]) -> int:
    generators = [0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3]
    chk = 1
    for value in values:
        top = chk >> 25
        chk = ((chk & 0x1FFFFFF) << 5) ^ value
        for i, generator in enumerate(generators):
            if (top >> i) & 1:
                chk ^= generator
    return chk


def _convertbits(values: list[int], frombits: int, tobits: int) -> bytes:
    acc = bits = 0
    result: list[int] = []
    for value in values:
        if value < 0 or value >> frombits:
            raise ValueError("invalid bech32 data")
        acc = (acc << frombits) | value
        bits += frombits
        while bits >= tobits:
            bits -= tobits
            result.append((acc >> bits) & ((1 << tobits) - 1))
    if bits >= frombits or ((acc << (tobits - bits)) & ((1 << tobits) - 1)):
        raise ValueError("invalid bech32 padding")
    return bytes(result)


def bech32_hash160(value: str) -> bytes:
    value = value.strip()
    if value.lower() != value and value.upper() != value:
        raise ValueError("mixed-case bech32")
    value = value.lower()
    pos = value.rfind("1")
    if pos < 1 or pos + 7 > len(value):
        raise ValueError("invalid bech32 separator")
    hrp, encoded = value[:pos], value[pos + 1 :]
    data = [CHARSET.index(c) for c in encoded]
    if _polymod([ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp] + data) != 1:
        raise ValueError("invalid bech32 checksum")
    if data[0] != 0:
        raise ValueError("only witness version zero is supported")
    program = _convertbits(data[1:-6], 5, 8)
    if len(program) != 20:
        raise ValueError("not a p2wpkh address")
    return program


def decode_line(line: str) -> bytes:
    value = line.strip()
    if len(value) == 40:
        try:
            return bytes.fromhex(value)
        except ValueError:
            pass
    if value.lower().startswith(("bc1", "tb1", "bcrt1")):
        return bech32_hash160(value)
    body = b58decode(value)
    if len(body) != 21 or body[0] not in (0, 5, 111, 196):
        raise ValueError("unsupported address payload")
    return body[1:]


def build(input_path: Path, output_path: Path) -> int:
    hashes: set[bytes] = set()
    errors = 0
    for line in input_path.read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        try:
            hashes.add(decode_line(line))
        except (ValueError, IndexError):
            errors += 1
    output_path.write_bytes(b"".join(sorted(hashes)))
    if errors:
        print(f"skipped {errors} invalid lines")
    return len(hashes)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(f"wrote {build(args.input, args.output)} unique hash160 records")


if __name__ == "__main__":
    main()
