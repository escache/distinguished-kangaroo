#!/usr/bin/env python3
"""Claim recovered Bitcoin puzzle coins to a destination address.

Builds a single sweep transaction that:
  - spends all UTXOs controlled by a recovered private key
  - pays the destination (default: the address below)
  - targets a *fast* confirmation fee rate from mempool.space
  - never spends more than 10% of the total coin value on fees

Dry-run by default (prints signed hex). Pass --broadcast to push.

Examples:
  python3 scripts/claim_recovered_btc.py --key <hex> --dry-run
  python3 scripts/claim_recovered_btc.py --file output/SOLVED.txt --broadcast
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import re
import struct
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from kangaroo_solver.secp256k1 import (  # noqa: E402
    N,
    compress_pubkey,
    mod_inv,
    scalar_mul,
)

# Default claim destination (native segwit P2WPKH).
DEFAULT_DESTINATION = "bc1q92lg6cyf6gxup7v4t5tapmx482n5w7ygw55mnl"
MAX_FEE_FRACTION = 0.10
MIN_RELAY_SAT_VB = 1
DUST_P2WPKH = 294
DEFAULT_API = "https://mempool.space/api"

BECH32_CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
SIGHASH_ALL = 0x01


# ---------------------------------------------------------------------------
# Hash / encoding helpers
# ---------------------------------------------------------------------------


def sha256(data: bytes) -> bytes:
    return hashlib.sha256(data).digest()


def hash256(data: bytes) -> bytes:
    return sha256(sha256(data))


def hash160(data: bytes) -> bytes:
    return hashlib.new("ripemd160", sha256(data)).digest()


def varint(n: int) -> bytes:
    if n < 0xFD:
        return bytes([n])
    if n <= 0xFFFF:
        return b"\xfd" + struct.pack("<H", n)
    if n <= 0xFFFFFFFF:
        return b"\xfe" + struct.pack("<I", n)
    return b"\xff" + struct.pack("<Q", n)


def ser_compact_size(n: int) -> bytes:
    return varint(n)


def b58encode(payload: bytes) -> str:
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    n = int.from_bytes(payload, "big")
    chars: list[str] = []
    while n:
        n, r = divmod(n, 58)
        chars.append(alphabet[r])
    # Only *leading* zero bytes become leading '1's in Base58Check.
    pad = 0
    for b in payload:
        if b == 0:
            pad += 1
        else:
            break
    return alphabet[0] * pad + "".join(reversed(chars))


def b58check(version: int, payload: bytes) -> str:
    body = bytes([version]) + payload
    return b58encode(body + hash256(body)[:4])


def _bech32_polymod(values: Iterable[int]) -> int:
    generators = [0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3]
    chk = 1
    for v in values:
        b = chk >> 25
        chk = ((chk & 0x1FFFFFF) << 5) ^ v
        for i in range(5):
            if (b >> i) & 1:
                chk ^= generators[i]
    return chk


def _bech32_hrp_expand(hrp: str) -> list[int]:
    return [ord(x) >> 5 for x in hrp] + [0] + [ord(x) & 31 for x in hrp]


def _convertbits(data: Iterable[int], frombits: int, tobits: int, pad: bool = True) -> list[int]:
    acc = 0
    bits = 0
    ret: list[int] = []
    maxv = (1 << tobits) - 1
    for value in data:
        if value < 0 or value >> frombits:
            raise ValueError("invalid convertbits input")
        acc = (acc << frombits) | value
        bits += frombits
        while bits >= tobits:
            bits -= tobits
            ret.append((acc >> bits) & maxv)
    if pad:
        if bits:
            ret.append((acc << (tobits - bits)) & maxv)
    elif bits >= frombits or ((acc << (tobits - bits)) & maxv):
        raise ValueError("invalid convertbits padding")
    return ret


def bech32_encode(hrp: str, witver: int, witprog: bytes) -> str:
    data = [witver] + _convertbits(witprog, 8, 5)
    combined = _bech32_hrp_expand(hrp) + data
    polymod = _bech32_polymod(combined + [0, 0, 0, 0, 0, 0]) ^ 1
    checksum = [(polymod >> 5 * (5 - i)) & 31 for i in range(6)]
    return hrp + "1" + "".join(BECH32_CHARSET[d] for d in data + checksum)


def bech32_decode(addr: str) -> tuple[str, int, bytes]:
    addr = addr.strip()
    if any(ord(x) < 33 or ord(x) > 126 for x in addr):
        raise ValueError("invalid bech32 characters")
    if addr.lower() != addr and addr.upper() != addr:
        raise ValueError("mixed-case bech32")
    addr = addr.lower()
    pos = addr.rfind("1")
    if pos < 1 or pos + 7 > len(addr):
        raise ValueError("invalid bech32 separator")
    hrp = addr[:pos]
    data_part = addr[pos + 1 :]
    try:
        data = [BECH32_CHARSET.index(c) for c in data_part]
    except ValueError as exc:
        raise ValueError("invalid bech32 charset") from exc
    if _bech32_polymod(_bech32_hrp_expand(hrp) + data) != 1:
        raise ValueError("invalid bech32 checksum")
    if data[0] > 16:
        raise ValueError("invalid witness version")
    decoded = _convertbits(data[1:-6], 5, 8, pad=False)
    if len(decoded) < 2 or len(decoded) > 40:
        raise ValueError("invalid witness program length")
    return hrp, data[0], bytes(decoded)


# ---------------------------------------------------------------------------
# Key / address derivation
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DerivedAddresses:
    priv: int
    pub_compressed: bytes
    pub_uncompressed: bytes
    p2pkh_compressed: str
    p2pkh_uncompressed: str
    p2wpkh: str
    hash160_compressed: bytes
    hash160_uncompressed: bytes


def parse_privkey(raw: str) -> int:
    text = raw.strip()
    if text.lower().startswith("0x"):
        text = text[2:]
    # WIF (compressed ends with 'k'..'z' typically; detect via base58 length)
    if re.fullmatch(r"[5KL][1-9A-HJ-NP-Za-km-z]{50,51}", text):
        return _wif_to_priv(text)
    if re.fullmatch(r"[0-9a-fA-F]{1,64}", text):
        return int(text, 16)
    if re.fullmatch(r"[0-9]+", text):
        return int(text, 10)
    raise ValueError("unrecognized private key format (need hex, decimal, or WIF)")


def _wif_to_priv(wif: str) -> int:
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    n = 0
    for ch in wif:
        n = n * 58 + alphabet.index(ch)
    raw = n.to_bytes(37 if len(wif) == 51 else 38, "big")
    # Handle leading zeros from '1' prefix in base58 (rare for WIF)
    while len(raw) < 37:
        raw = b"\x00" + raw
    if len(wif) == 52:
        # compressed WIF: 0x80 + 32-byte key + 0x01 + 4 checksum
        payload, chk = raw[:-4], raw[-4:]
        if hash256(payload)[:4] != chk:
            # try with extra leading zero
            raw = n.to_bytes((n.bit_length() + 7) // 8, "big")
            payload, chk = raw[:-4], raw[-4:]
        if hash256(payload)[:4] != chk:
            raise ValueError("invalid WIF checksum")
        if payload[0] != 0x80 or payload[-1] != 0x01:
            raise ValueError("invalid compressed WIF")
        return int.from_bytes(payload[1:-1], "big")
    payload, chk = raw[:-4], raw[-4:]
    if hash256(payload)[:4] != chk:
        raise ValueError("invalid WIF checksum")
    if payload[0] != 0x80:
        raise ValueError("invalid WIF version")
    return int.from_bytes(payload[1:33], "big")


def load_privkey_from_file(path: Path) -> int:
    text = path.read_text()
    for pat in (
        r"(?i)priv(?:ate)?[_\s-]?key\s*[=:]\s*(0x)?([0-9a-fA-F]+)",
        r"(?i)\bk\s*[=:]\s*(0x)?([0-9a-fA-F]+)",
        r"(?i)\bk135\s*[=:]\s*(0x)?([0-9a-fA-F]+)",
        r"\b(0x)?([0-9a-fA-F]{64})\b",
    ):
        m = re.search(pat, text)
        if m:
            return int(m.group(m.lastindex), 16)  # type: ignore[arg-type]
    raise ValueError(f"no private key found in {path}")


def derive_addresses(priv: int) -> DerivedAddresses:
    if not (1 <= priv < N):
        raise ValueError("private key out of range")
    point = scalar_mul(priv)
    if point is None:
        raise ValueError("invalid private key (point at infinity)")
    pub_c = bytes.fromhex(compress_pubkey(point))
    x, y = point
    pub_u = b"\x04" + x.to_bytes(32, "big") + y.to_bytes(32, "big")
    h160_c = hash160(pub_c)
    h160_u = hash160(pub_u)
    return DerivedAddresses(
        priv=priv,
        pub_compressed=pub_c,
        pub_uncompressed=pub_u,
        p2pkh_compressed=b58check(0x00, h160_c),
        p2pkh_uncompressed=b58check(0x00, h160_u),
        p2wpkh=bech32_encode("bc", 0, h160_c),
        hash160_compressed=h160_c,
        hash160_uncompressed=h160_u,
    )


# ---------------------------------------------------------------------------
# Script / ECDSA
# ---------------------------------------------------------------------------


def script_p2pkh(h160: bytes) -> bytes:
    return b"\x76\xa9\x14" + h160 + b"\x88\xac"


def script_p2wpkh(h160: bytes) -> bytes:
    return b"\x00\x14" + h160


def address_to_scriptpubkey(addr: str) -> bytes:
    if addr.startswith(("bc1", "BC1", "tb1", "TB1")):
        hrp, witver, witprog = bech32_decode(addr)
        if hrp not in ("bc", "tb"):
            raise ValueError(f"unsupported HRP: {hrp}")
        if witver == 0 and len(witprog) == 20:
            return bytes([0x00, 0x14]) + witprog
        if witver == 0 and len(witprog) == 32:
            return bytes([0x00, 0x20]) + witprog
        raise ValueError("unsupported witness program")
    # legacy base58 — P2PKH / P2SH
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    n = 0
    for ch in addr:
        n = n * 58 + alphabet.index(ch)
    raw = n.to_bytes(25, "big")
    if hash256(raw[:-4])[:4] != raw[-4:]:
        raise ValueError("invalid base58check checksum")
    ver, payload = raw[0], raw[1:-4]
    if ver == 0x00:
        return script_p2pkh(payload)
    if ver == 0x05:
        return b"\xa9\x14" + payload + b"\x87"
    raise ValueError(f"unsupported address version {ver:#x}")


def der_encode_sig(r: int, s: int) -> bytes:
    def enc_int(x: int) -> bytes:
        b = x.to_bytes(32, "big")
        b = b.lstrip(b"\x00") or b"\x00"
        if b[0] & 0x80:
            b = b"\x00" + b
        return b"\x02" + bytes([len(b)]) + b

    body = enc_int(r) + enc_int(s)
    return b"\x30" + bytes([len(body)]) + body


def _rfc6979_nonce(priv: int, message_hash: bytes) -> int:
    """Deterministic k per RFC 6979 (HMAC-SHA256)."""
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
        assert point is not None
        r = point[0] % N
        if r == 0:
            message_hash = sha256(message_hash + b"\x00")
            continue
        s = (mod_inv(k, N) * (z + r * priv)) % N
        if s == 0:
            message_hash = sha256(message_hash + b"\x01")
            continue
        # Low-S
        if s > N // 2:
            s = N - s
        return r, s


# ---------------------------------------------------------------------------
# Fee policy
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class FeePlan:
    total_sats: int
    vsize: int
    target_sat_vb: int
    fee_sats: int
    max_fee_sats: int
    capped: bool
    output_sats: int


def estimate_legacy_p2pkh_vsize(n_inputs: int, n_outputs: int = 1) -> int:
    """Rough vsize for tx with legacy P2PKH inputs and one P2WPKH output.

    Non-witness serialization size ≈ overhead + 148*inputs + 31*P2WPKH outs.
    """
    if n_inputs < 1:
        raise ValueError("need at least one input")
    return 10 + 148 * n_inputs + 31 * n_outputs


def estimate_p2wpkh_vsize(n_inputs: int, n_outputs: int = 1) -> int:
    """vsize for native segwit P2WPKH inputs → P2WPKH output."""
    if n_inputs < 1:
        raise ValueError("need at least one input")
    # weight ≈ 4*(overhead+outs+vin non-wit) + witness
    # common approximation: 10.5 + 68*n_in + 31*n_out  → ceil
    return (42 + 272 * n_inputs + 124 * n_outputs + 3) // 4


def plan_fee(
    total_sats: int,
    vsize: int,
    target_sat_vb: int,
    max_fraction: float = MAX_FEE_FRACTION,
    dust: int = DUST_P2WPKH,
) -> FeePlan:
    if total_sats <= 0:
        raise ValueError("no coins to spend")
    if vsize <= 0:
        raise ValueError("invalid vsize")
    max_fee = int(total_sats * max_fraction)
    if max_fee < MIN_RELAY_SAT_VB * vsize and total_sats > dust:
        # Still allow spending if 10% is below min-relay only when total is tiny;
        # otherwise refuse — would likely never confirm / be non-standard.
        pass
    desired = max(MIN_RELAY_SAT_VB, target_sat_vb) * vsize
    capped = desired > max_fee
    fee = min(desired, max_fee)
    # Never leave a dust output — fold dust into fee if needed (still ≤ max_fee
    # unless the whole UTXO is below dust+minfee, which we reject).
    output = total_sats - fee
    if output < dust:
        fee = total_sats - dust
        output = dust
        if fee < 0 or fee > max_fee:
            raise ValueError(
                f"total {total_sats} sats too small to claim under "
                f"{max_fraction:.0%} fee cap (need output ≥ {dust}, fee ≤ {max_fee})"
            )
        capped = True
    if fee < MIN_RELAY_SAT_VB * vsize:
        # Cap forced fee below min-relay — warn via capped flag; mempool may reject.
        capped = True
    return FeePlan(
        total_sats=total_sats,
        vsize=vsize,
        target_sat_vb=target_sat_vb,
        fee_sats=fee,
        max_fee_sats=max_fee,
        capped=capped,
        output_sats=output,
    )


# ---------------------------------------------------------------------------
# Transaction build / sign
# ---------------------------------------------------------------------------


@dataclass
class Utxo:
    txid: str
    vout: int
    value: int
    script_hex: str
    address: str
    kind: str  # "p2pkh" | "p2wpkh"


def ser_outpoint(txid: str, vout: int) -> bytes:
    return bytes.fromhex(txid)[::-1] + struct.pack("<I", vout)


def ser_tx_for_legacy_sighash(
    utxos: list[Utxo],
    input_index: int,
    script_code: bytes,
    dest_script: bytes,
    output_sats: int,
    locktime: int = 0,
) -> bytes:
    """BIP143-less legacy SIGHASH_ALL preimage serialization."""
    parts: list[bytes] = [struct.pack("<I", 2)]  # version 2
    parts.append(varint(len(utxos)))
    for i, u in enumerate(utxos):
        parts.append(ser_outpoint(u.txid, u.vout))
        if i == input_index:
            parts.append(varint(len(script_code)) + script_code)
        else:
            parts.append(varint(0))
        parts.append(struct.pack("<I", 0xFFFFFFFF))  # sequence
    parts.append(varint(1))  # one output
    parts.append(struct.pack("<Q", output_sats))
    parts.append(varint(len(dest_script)) + dest_script)
    parts.append(struct.pack("<I", locktime))
    parts.append(struct.pack("<I", SIGHASH_ALL))
    return b"".join(parts)


def ser_tx_for_bip143_sighash(
    utxos: list[Utxo],
    input_index: int,
    script_code: bytes,
    amount: int,
    dest_script: bytes,
    output_sats: int,
    locktime: int = 0,
) -> bytes:
    """BIP143 SIGHASH_ALL preimage for P2WPKH."""
    version = struct.pack("<I", 2)
    prevouts = b"".join(ser_outpoint(u.txid, u.vout) for u in utxos)
    sequences = b"".join(struct.pack("<I", 0xFFFFFFFF) for _ in utxos)
    outpoint = ser_outpoint(utxos[input_index].txid, utxos[input_index].vout)
    outputs = struct.pack("<Q", output_sats) + varint(len(dest_script)) + dest_script
    return b"".join(
        [
            version,
            hash256(prevouts),
            hash256(sequences),
            outpoint,
            varint(len(script_code)) + script_code,
            struct.pack("<Q", amount),
            struct.pack("<I", 0xFFFFFFFF),
            hash256(outputs),
            struct.pack("<I", locktime),
            struct.pack("<I", SIGHASH_ALL),
        ]
    )


def build_signed_tx(
    priv: int,
    addrs: DerivedAddresses,
    utxos: list[Utxo],
    dest_addr: str,
    fee_plan: FeePlan,
) -> bytes:
    dest_script = address_to_scriptpubkey(dest_addr)
    output_sats = fee_plan.output_sats
    signed_scripts: list[bytes] = []
    witnesses: list[bytes] = []

    for i, u in enumerate(utxos):
        if u.kind == "p2pkh":
            # Choose compressed vs uncompressed pubkey to match scriptPubKey.
            spk = bytes.fromhex(u.script_hex) if u.script_hex else script_p2pkh(
                addrs.hash160_compressed
            )
            if spk == script_p2pkh(addrs.hash160_compressed):
                pub = addrs.pub_compressed
                script_code = script_p2pkh(addrs.hash160_compressed)
            elif spk == script_p2pkh(addrs.hash160_uncompressed):
                pub = addrs.pub_uncompressed
                script_code = script_p2pkh(addrs.hash160_uncompressed)
            else:
                # Fall back: try compressed (puzzle standard).
                pub = addrs.pub_compressed
                script_code = spk
            preimage = ser_tx_for_legacy_sighash(
                utxos, i, script_code, dest_script, output_sats
            )
            r, s = ecdsa_sign(priv, hash256(preimage))
            sig = der_encode_sig(r, s) + bytes([SIGHASH_ALL])
            script_sig = (
                bytes([len(sig)]) + sig + bytes([len(pub)]) + pub
            )
            signed_scripts.append(script_sig)
            witnesses.append(b"\x00")  # empty witness for legacy input
        elif u.kind == "p2wpkh":
            pub = addrs.pub_compressed
            script_code = script_p2pkh(addrs.hash160_compressed)  # BIP143
            preimage = ser_tx_for_bip143_sighash(
                utxos, i, script_code, u.value, dest_script, output_sats
            )
            r, s = ecdsa_sign(priv, hash256(preimage))
            sig = der_encode_sig(r, s) + bytes([SIGHASH_ALL])
            signed_scripts.append(b"")  # empty scriptSig
            wit = varint(2) + bytes([len(sig)]) + sig + bytes([len(pub)]) + pub
            witnesses.append(wit)
        else:
            raise ValueError(f"unsupported utxo kind: {u.kind}")

    has_witness = any(u.kind == "p2wpkh" for u in utxos)
    parts: list[bytes] = [struct.pack("<I", 2)]
    if has_witness:
        parts.append(b"\x00\x01")  # marker + flag
    parts.append(varint(len(utxos)))
    for i, u in enumerate(utxos):
        parts.append(ser_outpoint(u.txid, u.vout))
        ss = signed_scripts[i]
        parts.append(varint(len(ss)) + ss)
        parts.append(struct.pack("<I", 0xFFFFFFFF))
    parts.append(varint(1))
    parts.append(struct.pack("<Q", output_sats))
    parts.append(varint(len(dest_script)) + dest_script)
    if has_witness:
        for w in witnesses:
            parts.append(w)
    parts.append(struct.pack("<I", 0))  # locktime
    return b"".join(parts)


# ---------------------------------------------------------------------------
# Network I/O
# ---------------------------------------------------------------------------


def http_get_json(url: str, timeout: float = 30.0) -> object:
    req = urllib.request.Request(url, headers={"User-Agent": "claim-recovered-btc/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def http_get_text(url: str, timeout: float = 30.0) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "claim-recovered-btc/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode()


def http_post_text(url: str, body: str, timeout: float = 30.0) -> str:
    data = body.encode()
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "User-Agent": "claim-recovered-btc/1.0",
            "Content-Type": "text/plain",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode()


def fetch_fast_sat_vb(api: str) -> int:
    """Prefer mempool.space fastestFee; fall back to a high default."""
    try:
        data = http_get_json(f"{api}/v1/fees/recommended")
        if isinstance(data, dict):
            for key in ("fastestFee", "halfHourFee", "hourFee"):
                val = data.get(key)
                if isinstance(val, (int, float)) and val > 0:
                    return int(val)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, ValueError):
        pass
    return 50  # conservative fast fallback (sat/vB)


def fetch_address_utxos(api: str, address: str) -> list[dict]:
    try:
        data = http_get_json(f"{api}/address/{address}/utxo")
    except urllib.error.HTTPError as exc:
        # 400/404: treat as no UTXOs (invalid/empty address on some explorers).
        if exc.code in (400, 404):
            return []
        raise
    if not isinstance(data, list):
        return []
    return data


def classify_script(script_hex: str, addrs: DerivedAddresses) -> str | None:
    if not script_hex:
        return None
    raw = bytes.fromhex(script_hex)
    if raw == script_p2pkh(addrs.hash160_compressed) or raw == script_p2pkh(
        addrs.hash160_uncompressed
    ):
        return "p2pkh"
    if raw == script_p2wpkh(addrs.hash160_compressed):
        return "p2wpkh"
    return None


def collect_utxos(api: str, addrs: DerivedAddresses) -> list[Utxo]:
    candidates = [
        (addrs.p2pkh_compressed, "p2pkh"),
        (addrs.p2pkh_uncompressed, "p2pkh"),
        (addrs.p2wpkh, "p2wpkh"),
    ]
    # Deduplicate addresses (compressed == uncompressed only if hash collision — never)
    seen_addr: set[str] = set()
    out: list[Utxo] = []
    seen_out: set[tuple[str, int]] = set()
    for address, kind in candidates:
        if address in seen_addr:
            continue
        seen_addr.add(address)
        for entry in fetch_address_utxos(api, address):
            txid = str(entry.get("txid", ""))
            vout = int(entry.get("vout", 0))
            value = int(entry.get("value", 0))
            if not txid or value <= 0:
                continue
            key = (txid, vout)
            if key in seen_out:
                continue
            seen_out.add(key)
            status = entry.get("status") or {}
            if isinstance(status, dict) and status.get("confirmed") is False:
                # Still spendable; include unconfirmed.
                pass
            script_hex = ""
            # Prefer script from prevout if API embeds it; else derive.
            prevout = entry.get("prevout") or {}
            if isinstance(prevout, dict) and prevout.get("scriptpubkey"):
                script_hex = str(prevout["scriptpubkey"])
            if not script_hex:
                if kind == "p2pkh":
                    h160 = (
                        addrs.hash160_compressed
                        if address == addrs.p2pkh_compressed
                        else addrs.hash160_uncompressed
                    )
                    script_hex = script_p2pkh(h160).hex()
                else:
                    script_hex = script_p2wpkh(addrs.hash160_compressed).hex()
            detected = classify_script(script_hex, addrs) or kind
            out.append(
                Utxo(
                    txid=txid,
                    vout=vout,
                    value=value,
                    script_hex=script_hex,
                    address=address,
                    kind=detected,
                )
            )
    return out


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=False)
    src.add_argument("--key", help="Private key hex / decimal / WIF")
    src.add_argument("--file", type=Path, help="Read key from SOLVED.txt-style file")
    ap.add_argument(
        "--destination",
        "-d",
        default=DEFAULT_DESTINATION,
        help=f"Destination address (default: {DEFAULT_DESTINATION})",
    )
    ap.add_argument(
        "--max-fee-fraction",
        type=float,
        default=MAX_FEE_FRACTION,
        help="Hard cap on fee as a fraction of total coin (default: 0.10)",
    )
    ap.add_argument(
        "--fee-rate",
        type=int,
        default=None,
        help="Override target sat/vB (default: mempool fastestFee)",
    )
    ap.add_argument("--api", default=DEFAULT_API, help="Esplora-compatible API base URL")
    ap.add_argument(
        "--broadcast",
        action="store_true",
        help="Broadcast the signed transaction (default: dry-run only)",
    )
    ap.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Print plan + signed hex without broadcasting (default)",
    )
    ap.add_argument(
        "-o",
        "--out",
        type=Path,
        help="Write signed raw tx hex to this path",
    )
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_arg_parser()
    args = ap.parse_args(argv)

    if args.max_fee_fraction <= 0 or args.max_fee_fraction > 1:
        print("error: --max-fee-fraction must be in (0, 1]", file=sys.stderr)
        return 2

    raw_key = args.key or os.environ.get("CLAIM_PRIVKEY")
    if args.file:
        priv = load_privkey_from_file(args.file)
    elif raw_key:
        priv = parse_privkey(raw_key)
    else:
        ap.error("provide --key, --file, or CLAIM_PRIVKEY env var")

    try:
        dest_script = address_to_scriptpubkey(args.destination)
    except ValueError as exc:
        print(f"error: bad destination address: {exc}", file=sys.stderr)
        return 2
    del dest_script  # validated

    addrs = derive_addresses(priv)
    print("Derived addresses for recovered key:", flush=True)
    print(f"  P2PKH compressed:   {addrs.p2pkh_compressed}", flush=True)
    print(f"  P2PKH uncompressed: {addrs.p2pkh_uncompressed}", flush=True)
    print(f"  P2WPKH:             {addrs.p2wpkh}", flush=True)
    print(f"Destination:          {args.destination}", flush=True)

    print(f"\nFetching UTXOs via {args.api} ...", flush=True)
    try:
        utxos = collect_utxos(args.api, addrs)
    except Exception as exc:  # noqa: BLE001 — CLI boundary
        print(f"error: failed to fetch UTXOs: {exc}", file=sys.stderr)
        return 1

    if not utxos:
        print("No UTXOs found for this key. Nothing to claim.")
        return 1

    total = sum(u.value for u in utxos)
    print(f"Found {len(utxos)} UTXO(s), total {total} sats ({total / 1e8:.8f} BTC)")
    for u in utxos:
        print(f"  {u.txid}:{u.vout}  {u.value} sats  ({u.kind} @ {u.address})")

    # Size estimate: mixed inputs use conservative legacy sizing per P2PKH input.
    n_legacy = sum(1 for u in utxos if u.kind == "p2pkh")
    n_segwit = sum(1 for u in utxos if u.kind == "p2wpkh")
    if n_segwit and not n_legacy:
        vsize = estimate_p2wpkh_vsize(n_segwit, 1)
    elif n_legacy and not n_segwit:
        vsize = estimate_legacy_p2pkh_vsize(n_legacy, 1)
    else:
        # Mixed: approximate as legacy-sized for fee safety (overpay slightly).
        vsize = estimate_legacy_p2pkh_vsize(n_legacy, 1) + 68 * n_segwit

    if args.fee_rate is not None:
        target_rate = max(MIN_RELAY_SAT_VB, args.fee_rate)
        print(f"\nFee rate override: {target_rate} sat/vB")
    else:
        target_rate = fetch_fast_sat_vb(args.api)
        print(f"\nFast confirmation target: {target_rate} sat/vB (mempool recommended)")

    try:
        plan = plan_fee(total, vsize, target_rate, max_fraction=args.max_fee_fraction)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    effective = plan.fee_sats / plan.vsize if plan.vsize else 0
    print("Fee plan:")
    print(f"  estimated vsize:  {plan.vsize} vB")
    print(f"  max fee (10%):    {plan.max_fee_sats} sats")
    print(f"  chosen fee:       {plan.fee_sats} sats ({effective:.1f} sat/vB)")
    print(f"  claim output:     {plan.output_sats} sats → {args.destination}")
    if plan.capped:
        print(
            "  note: fee capped at "
            f"{args.max_fee_fraction:.0%} of total — confirmation may be slower "
            "than unrestricted fastestFee"
        )

    raw = build_signed_tx(priv, addrs, utxos, args.destination, plan)
    raw_hex = raw.hex()
    txid_hex = _txid_from_raw(raw, has_witness=any(u.kind == "p2wpkh" for u in utxos))

    print(f"\nSigned transaction ({len(raw)} bytes):")
    print(f"  txid: {txid_hex}")
    print(f"  hex:  {raw_hex}")

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(raw_hex + "\n")
        print(f"Wrote raw hex to {args.out}")

    if args.broadcast:
        print(f"\nBroadcasting to {args.api}/tx ...")
        try:
            result = http_post_text(f"{args.api}/tx", raw_hex)
        except Exception as exc:  # noqa: BLE001
            print(f"error: broadcast failed: {exc}", file=sys.stderr)
            return 1
        print(f"Broadcast OK: {result.strip()}")
    else:
        print("\nDry-run only. Re-run with --broadcast to push to the network.")

    return 0


def _txid_from_raw(raw: bytes, has_witness: bool) -> str:
    """Compute legacy txid (hash256 of non-witness serialization)."""
    if not has_witness:
        return hash256(raw)[::-1].hex()
    # Strip marker/flag and witness fields for txid.
    # version(4) + 0001 + vin + vout + witnesses + locktime(4)
    if raw[4:6] != b"\x00\x01":
        return hash256(raw)[::-1].hex()
    version = raw[:4]
    body = raw[6:]  # after marker/flag
    # Parse vins
    def read_varint(buf: bytes, i: int) -> tuple[int, int]:
        prefix = buf[i]
        if prefix < 0xFD:
            return prefix, i + 1
        if prefix == 0xFD:
            return struct.unpack_from("<H", buf, i + 1)[0], i + 3
        if prefix == 0xFE:
            return struct.unpack_from("<I", buf, i + 1)[0], i + 5
        return struct.unpack_from("<Q", buf, i + 1)[0], i + 9

    i = 0
    n_in, i = read_varint(body, i)
    for _ in range(n_in):
        i += 36  # outpoint
        script_len, i = read_varint(body, i)
        i += script_len
        i += 4  # sequence
    n_out, i = read_varint(body, i)
    for _ in range(n_out):
        i += 8  # value
        script_len, i = read_varint(body, i)
        i += script_len
    # remainder is witnesses + locktime; locktime is last 4 bytes of raw
    locktime = raw[-4:]
    no_wit = version + body[:i] + locktime
    return hash256(no_wit)[::-1].hex()


if __name__ == "__main__":
    raise SystemExit(main())
