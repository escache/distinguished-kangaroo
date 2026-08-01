#!/usr/bin/env python3
"""Derive SegWit addresses from Aranyn pubkeys and hunt on-chain ECDSA r reuse."""

from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.request
from pathlib import Path

from kangaroo_solver.block1 import (
    MESSAGE,
    PUBLIC_KEY_COMPRESSED,
    PUBLIC_KEY_UNCOMPRESSED,
    R,
    S,
    SIGNER_PUBLIC_KEY,
    Z,
)

BASE = "https://mempool.space/api"
OUT_JSON = Path("output/segwit_aranyn_r_scan.json")
OUT_MD = Path("output/segwit_aranyn_r_scan.md")

ARANYN_R_HEX = f"{R:064x}"
DER_R_PREFIX = f"30440220{ARANYN_R_HEX}"  # common 33-byte r DER prefix
DER_R_PREFIX_ALT = f"3045022100{ARANYN_R_HEX}"  # 32-byte r with leading zero pad

CHARSET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
BECH32_GEN = [0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3]


def get_json(url: str, retries: int = 4) -> dict | list:
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "segwit-r-scan/1"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.loads(r.read())
        except Exception:
            if i == retries - 1:
                raise
            time.sleep(2**i)
    raise RuntimeError("unreachable")


def hash160(data: bytes) -> bytes:
    return hashlib.new("ripemd160", hashlib.sha256(data).digest()).digest()


def b58encode(data: bytes) -> str:
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    num = int.from_bytes(data, "big")
    out = ""
    while num > 0:
        num, rem = divmod(num, 58)
        out = alphabet[rem] + out
    pad = 0
    for b in data:
        if b == 0:
            pad += 1
        else:
            break
    return alphabet[0] * pad + out


def base58check(version: int, payload: bytes) -> str:
    raw = bytes([version]) + payload
    chk = hashlib.sha256(hashlib.sha256(raw).digest()).digest()[:4]
    return b58encode(raw + chk)


def bech32_polymod(values: list[int]) -> int:
    chk = 1
    for v in values:
        top = chk >> 25
        chk = ((chk & 0x1FFFFFF) << 5) ^ v
        for i in range(5):
            chk ^= BECH32_GEN[i] if ((top >> i) & 1) else 0
    return chk


def bech32_hrp_expand(hrp: str) -> list[int]:
    return [ord(x) >> 5 for x in hrp] + [0] + [ord(x) & 31 for x in hrp]


def bech32_create_checksum(hrp: str, data: list[int]) -> list[int]:
    values = bech32_hrp_expand(hrp) + data
    polymod = bech32_polymod(values + [0, 0, 0, 0, 0, 0]) ^ 1
    return [(polymod >> 5 * (5 - i)) & 31 for i in range(6)]


def convertbits(data: bytes, frombits: int, tobits: int, pad: bool = True) -> list[int] | None:
    acc = 0
    bits = 0
    ret: list[int] = []
    maxv = (1 << tobits) - 1
    max_acc = (1 << (frombits + tobits - 1)) - 1
    for value in data:
        if value < 0 or (value >> frombits):
            return None
        acc = ((acc << frombits) | value) & max_acc
        bits += frombits
        while bits >= tobits:
            bits -= tobits
            ret.append((acc >> bits) & maxv)
    if pad:
        if bits:
            ret.append((acc << (tobits - bits)) & maxv)
    elif bits >= frombits or ((acc << (tobits - bits)) & maxv):
        return None
    return ret


def bech32_encode(hrp: str, witver: int, witprog: bytes) -> str:
    data = [witver] + (convertbits(witprog, 8, 5) or [])
    combined = data + bech32_create_checksum(hrp, data)
    return hrp + "1" + "".join(CHARSET[d] for d in combined)


def derive_address_variants(label: str, pubkey_hex: str) -> list[dict]:
    pub = bytes.fromhex(pubkey_hex.removeprefix("0x"))
    h160 = hash160(pub)
    p2wpkh = bech32_encode("bc", 0, h160)
    redeem = b"\x00\x14" + h160
    p2sh_p2wpkh = base58check(0x05, hash160(redeem))
    p2pkh = base58check(0x00, h160)
    return [
        {"label": label, "type": "p2pkh", "address": p2pkh, "pubkey": pubkey_hex, "hash160": h160.hex()},
        {"label": label, "type": "p2wpkh", "address": p2wpkh, "pubkey": pubkey_hex, "hash160": h160.hex()},
        {"label": label, "type": "p2sh-p2wpkh", "address": p2sh_p2wpkh, "pubkey": pubkey_hex, "hash160": h160.hex()},
    ]


def parse_der_rs(sig_hex: str) -> tuple[int, int] | None:
    try:
        raw = bytes.fromhex(sig_hex)
    except ValueError:
        return None
    # strip sighash byte if present
    if raw and raw[-1] in (0x01, 0x02, 0x03, 0x81, 0x82, 0x83):
        raw = raw[:-1]
    if len(raw) < 8 or raw[0] != 0x30:
        return None
    i = 2
    if raw[1] & 0x80:
        n = raw[1] & 0x7F
        i = 2 + n
    if raw[i] != 0x02:
        return None
    rlen = raw[i + 1]
    r = int.from_bytes(raw[i + 2 : i + 2 + rlen], "big")
    j = i + 2 + rlen
    if j >= len(raw) or raw[j] != 0x02:
        return None
    slen = raw[j + 1]
    s = int.from_bytes(raw[j + 2 : j + 2 + slen], "big")
    return r, s


def collect_signatures_from_tx(tx: dict) -> list[dict]:
    sigs: list[dict] = []
    for vi, vin in enumerate(tx.get("vin", [])):
        for field, blob in (
            ("scriptsig", vin.get("scriptsig", "")),
            ("inner_redeem", vin.get("inner_redeemscript_asm", "")),
        ):
            if blob and re.fullmatch(r"[0-9a-fA-F]+", blob):
                sigs.append({"vin": vi, "source": field, "hex": blob.lower()})
        for wi, witem in enumerate(vin.get("witness") or []):
            if witem and re.fullmatch(r"[0-9a-fA-F]+", witem):
                sigs.append({"vin": vi, "source": f"witness[{wi}]", "hex": witem.lower()})
    return sigs


def scan_address(entry: dict, max_txs: int = 500) -> dict:
    addr = entry["address"]
    rec: dict = {**entry, "chain_stats": {}, "tx_count": 0, "spend_txs": 0, "r_hits": [], "error": None}
    try:
        info = get_json(f"{BASE}/address/{addr}")
        rec["chain_stats"] = info.get("chain_stats", {})
        rec["tx_count"] = rec["chain_stats"].get("tx_count", 0)
    except Exception as exc:  # noqa: BLE001
        rec["error"] = str(exc)
        return rec

    if rec["tx_count"] == 0:
        return rec

    txs = get_json(f"{BASE}/address/{addr}/txs")
    if isinstance(txs, list):
        txs = txs[:max_txs]

    for tx_summary in txs:
        txid = tx_summary["txid"]
        full = get_json(f"{BASE}/tx/{txid}")
        is_spend = any(
            (vin.get("prevout") or {}).get("scriptpubkey_address") == addr for vin in full.get("vin", [])
        )
        if not is_spend:
            continue
        rec["spend_txs"] += 1
        blob = json.dumps(full).lower()
        if ARANYN_R_HEX in blob or DER_R_PREFIX in blob or DER_R_PREFIX_ALT in blob:
            for sig in collect_signatures_from_tx(full):
                parsed = parse_der_rs(sig["hex"])
                if not parsed:
                    continue
                r_val, s_val = parsed
                if r_val == R:
                    rec["r_hits"].append(
                        {
                            "txid": txid,
                            "block": full.get("status", {}).get("block_height"),
                            "vin": sig["vin"],
                            "source": sig["source"],
                            "r": f"{r_val:064x}",
                            "s": f"{s_val:064x}",
                            "sig_hex": sig["hex"][:160],
                        }
                    )
        time.sleep(0.05)

    return rec


def relay_cluster_bc1() -> list[str]:
    path = Path("output/chain_relationship_map.json")
    if not path.exists():
        return []
    data = json.loads(path.read_text())
    addrs: set[str] = set()
    for node in data.get("graph", {}).get("nodes", []):
        if node.get("kind") == "address" and str(node.get("label", "")).startswith("bc1"):
            addrs.add(node["label"])
    return sorted(addrs)


def scan_cluster_bc1_for_r(addrs: list[str], max_addrs: int = 40) -> list[dict]:
    hits: list[dict] = []
    for addr in addrs[:max_addrs]:
        try:
            stats = get_json(f"{BASE}/address/{addr}")
        except Exception:
            continue
        if stats.get("chain_stats", {}).get("spent_txo_count", 0) == 0:
            continue
        for tx_summary in get_json(f"{BASE}/address/{addr}/txs")[:50]:
            full = get_json(f"{BASE}/tx/{tx_summary['txid']}")
            blob = json.dumps(full).lower()
            if ARANYN_R_HEX not in blob and DER_R_PREFIX not in blob:
                continue
            for sig in collect_signatures_from_tx(full):
                parsed = parse_der_rs(sig["hex"])
                if parsed and parsed[0] == R:
                    hits.append(
                        {
                            "address": addr,
                            "txid": tx_summary["txid"],
                            "block": full.get("status", {}).get("block_height"),
                            "source": sig["source"],
                            "s": f"{parsed[1]:064x}",
                        }
                    )
        time.sleep(0.05)
    return hits


def main() -> int:
    targets = (
        derive_address_variants("block1_R_compressed", PUBLIC_KEY_COMPRESSED)
        + derive_address_variants("block1_R_uncompressed", PUBLIC_KEY_UNCOMPRESSED)
        + derive_address_variants("signer_P", SIGNER_PUBLIC_KEY)
    )

    print("SegWit / legacy address variants for Aranyn pubkeys", flush=True)
    for t in targets:
        print(f"  [{t['label']}] {t['type']}: {t['address']}", flush=True)

    scanned = [scan_address(t) for t in targets]
    cluster_addrs = relay_cluster_bc1()
    cluster_hits = scan_cluster_bc1_for_r(cluster_addrs) if cluster_addrs else []

    any_r = [s for s in scanned if s.get("r_hits")]
    active = [s for s in scanned if s.get("tx_count", 0) > 0]

    report = {
        "aranyn_r": f"0x{ARANYN_R_HEX}",
        "offchain_z": f"0x{Z:064x}",
        "offchain_s": f"0x{S:064x}",
        "message": MESSAGE.decode(),
        "derived_addresses": targets,
        "address_scans": scanned,
        "summary": {
            "variants_checked": len(targets),
            "with_any_tx_activity": len(active),
            "with_spend_activity": sum(1 for s in scanned if s.get("spend_txs", 0) > 0),
            "r_hits_on_derived_addresses": sum(len(s.get("r_hits", [])) for s in scanned),
            "relay_cluster_bc1_checked": len(cluster_addrs),
            "r_hits_in_relay_cluster": len(cluster_hits),
        },
        "relay_cluster_r_hits": cluster_hits,
        "nonce_reuse_possible": bool(any_r or cluster_hits),
        "note": (
            "P2WPKH and P2SH-P2WPKH spends put ECDSA (r,s) in witness[0]; "
            "Taproot (bc1p) uses Schnorr and cannot match ECDSA r. "
            "Nonce reuse needs a second signature with same r from signer P."
        ),
    }

    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2))
    lines = [
        "# SegWit Aranyn r-scan",
        "",
        f"Target r (Block 1 x-coord): `0x{ARANYN_R_HEX}`",
        "",
        "## Derived addresses",
        "",
    ]
    for t in targets:
        lines.append(f"- **{t['label']}** `{t['type']}` → `{t['address']}`")
    lines.extend(
        [
            "",
            "## Results",
            "",
            f"- Variants checked: **{report['summary']['variants_checked']}**",
            f"- Any tx activity: **{report['summary']['with_any_tx_activity']}**",
            f"- Spend activity: **{report['summary']['with_spend_activity']}**",
            f"- r hits on derived addresses: **{report['summary']['r_hits_on_derived_addresses']}**",
            f"- Relay cluster bc1 checked: **{report['summary']['relay_cluster_bc1_checked']}**",
            f"- r hits in relay cluster: **{report['summary']['r_hits_in_relay_cluster']}**",
            "",
        ]
    )
    if any_r:
        lines.append("### r hits (derived addresses)")
        for s in any_r:
            for h in s["r_hits"]:
                lines.append(f"- `{s['address']}` tx `{h['txid']}` witness `{h['source']}` s=`{h['s']}`")
    else:
        lines.append("No on-chain ECDSA signature with Aranyn r on derived SegWit/legacy addresses.")
    if cluster_hits:
        lines.append("")
        lines.append("### r hits (relay cluster bc1)")
        for h in cluster_hits:
            lines.append(f"- `{h['address']}` tx `{h['txid']}`")
    lines.append("")
    lines.append(report["note"])
    OUT_MD.write_text("\n".join(lines))

    print(f"\nWrote {OUT_JSON} and {OUT_MD}", flush=True)
    print(f"Active addresses: {len(active)}", flush=True)
    print(f"r hits: {report['summary']['r_hits_on_derived_addresses'] + len(cluster_hits)}", flush=True)
    return 0 if not report["nonce_reuse_possible"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
