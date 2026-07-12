#!/usr/bin/env python3
"""Scan Bitcoin testnet/signet and Ethereum testnets for Aranyn pubkey activity / duplicate r."""

from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.request
from pathlib import Path

from scan_segwit_aranyn_r import (
    ARANYN_R_HEX,
    DER_R_PREFIX,
    DER_R_PREFIX_ALT,
    bech32_encode,
    base58check,
    collect_signatures_from_tx,
    hash160,
    parse_der_rs,
)
from kangaroo_solver.block1 import (
    MESSAGE,
    PUBLIC_KEY_COMPRESSED,
    PUBLIC_KEY_UNCOMPRESSED,
    R,
    S,
    SIGNER_PUBLIC_KEY,
    Z,
)
from kangaroo_solver.secp256k1 import decompress_pubkey

OUT_JSON = Path("output/testnet_aranyn_scan.json")
OUT_MD = Path("output/testnet_aranyn_scan.md")

NETWORKS = {
    "btc_testnet": "https://mempool.space/testnet/api",
    "btc_signet": "https://mempool.space/signet/api",
}

# testnet P2PKH=0x6f, P2SH=0xc4, bech32 hrp=tb
# signet uses same address versions as testnet
BTC_NET_PARAMS = {
    "btc_testnet": {"p2pkh": 0x6F, "p2sh": 0xC4, "bech32_hrp": "tb"},
    "btc_signet": {"p2pkh": 0x6F, "p2sh": 0xC4, "bech32_hrp": "tb"},
}

ETH_TESTNETS = {
    "sepolia": "https://eth-sepolia.blockscout.com/api/v2/addresses",
    "holesky": "https://eth-holesky.blockscout.com/api/v2/addresses",
}


def get_json(url: str, retries: int = 4) -> dict | list:
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "testnet-aranyn-scan/1"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.loads(r.read())
        except Exception:
            if i == retries - 1:
                raise
            time.sleep(2**i)
    raise RuntimeError("unreachable")


def keccak256(data: bytes) -> bytes:
    try:
        import sha3

        return sha3.keccak_256(data).digest()
    except ImportError:
        from Crypto.Hash import keccak

        k = keccak.new(digest_bits=256)
        k.update(data)
        return k.digest()


def eth_address(pub_hex: str) -> str:
    x, y = decompress_pubkey(pub_hex)
    digest = keccak256(x.to_bytes(32, "big") + y.to_bytes(32, "big"))
    return "0x" + digest[-20:].hex()


def derive_btc_variants(label: str, pubkey_hex: str, net: str) -> list[dict]:
    params = BTC_NET_PARAMS[net]
    pub = bytes.fromhex(pubkey_hex.removeprefix("0x"))
    h160 = hash160(pub)
    redeem = b"\x00\x14" + h160
    return [
        {
            "network": net,
            "label": label,
            "type": "p2pkh",
            "address": base58check(params["p2pkh"], h160),
            "pubkey": pubkey_hex,
            "hash160": h160.hex(),
        },
        {
            "network": net,
            "label": label,
            "type": "p2wpkh",
            "address": bech32_encode(params["bech32_hrp"], 0, h160),
            "pubkey": pubkey_hex,
            "hash160": h160.hex(),
        },
        {
            "network": net,
            "label": label,
            "type": "p2sh-p2wpkh",
            "address": base58check(params["p2sh"], hash160(redeem)),
            "pubkey": pubkey_hex,
            "hash160": h160.hex(),
        },
    ]


def scan_btc_address(base: str, entry: dict, max_txs: int = 200) -> dict:
    addr = entry["address"]
    rec = {**entry, "chain_stats": {}, "tx_count": 0, "spend_txs": 0, "r_hits": [], "error": None}
    try:
        info = get_json(f"{base}/address/{addr}")
        rec["chain_stats"] = info.get("chain_stats", {})
        rec["tx_count"] = rec["chain_stats"].get("tx_count", 0)
    except Exception as exc:  # noqa: BLE001
        rec["error"] = str(exc)
        return rec

    if rec["tx_count"] == 0:
        return rec

    txs = get_json(f"{base}/address/{addr}/txs")
    if isinstance(txs, list):
        txs = txs[:max_txs]

    for tx_summary in txs:
        txid = tx_summary["txid"]
        full = get_json(f"{base}/tx/{txid}")
        is_spend = any(
            (vin.get("prevout") or {}).get("scriptpubkey_address") == addr for vin in full.get("vin", [])
        )
        if not is_spend:
            continue
        rec["spend_txs"] += 1
        blob = json.dumps(full).lower()
        if ARANYN_R_HEX not in blob and DER_R_PREFIX not in blob and DER_R_PREFIX_ALT not in blob:
            continue
        for sig in collect_signatures_from_tx(full):
            parsed = parse_der_rs(sig["hex"])
            if parsed and parsed[0] == R:
                rec["r_hits"].append(
                    {
                        "txid": txid,
                        "block": full.get("status", {}).get("block_height"),
                        "vin": sig["vin"],
                        "source": sig["source"],
                        "s": f"{parsed[1]:064x}",
                    }
                )
        time.sleep(0.04)

    return rec


def scan_eth_testnet(net: str, base: str, label: str, pub: str) -> dict:
    addr = eth_address(pub)
    rec = {
        "network": net,
        "label": label,
        "address": addr,
        "pubkey": pub,
        "tx_count": None,
        "balance": None,
        "error": None,
    }
    try:
        info = get_json(f"{base}/{addr}")
        rec["tx_count"] = info.get("transactions_count")
        rec["balance"] = info.get("coin_balance")
        rec["has_activity"] = bool(rec["tx_count"]) if rec["tx_count"] is not None else False
    except Exception as exc:  # noqa: BLE001
        rec["error"] = str(exc)
        rec["has_activity"] = False
    return rec


def main() -> int:
    pubkeys = [
        ("block1_R_compressed", PUBLIC_KEY_COMPRESSED),
        ("block1_R_uncompressed", PUBLIC_KEY_UNCOMPRESSED),
        ("signer_P", SIGNER_PUBLIC_KEY),
    ]

    btc_derived: list[dict] = []
    for net in NETWORKS:
        for label, pub in pubkeys:
            btc_derived.extend(derive_btc_variants(label, pub, net))

    print("Bitcoin testnet / signet derived addresses", flush=True)
    for d in btc_derived:
        print(f"  [{d['network']}] {d['label']} {d['type']}: {d['address']}", flush=True)

    btc_scans: list[dict] = []
    for entry in btc_derived:
        base = NETWORKS[entry["network"]]
        btc_scans.append(scan_btc_address(base, entry))
        time.sleep(0.05)

    eth_addrs = {
        "block1_R": eth_address(PUBLIC_KEY_COMPRESSED),
        "signer_P": eth_address(SIGNER_PUBLIC_KEY),
    }
    print("\nEthereum testnet addresses (same as mainnet derivation)", flush=True)
    for k, a in eth_addrs.items():
        print(f"  {k}: {a}", flush=True)

    eth_scans: list[dict] = []
    for net, base in ETH_TESTNETS.items():
        for label, pub in [("block1_R", PUBLIC_KEY_COMPRESSED), ("signer_P", SIGNER_PUBLIC_KEY)]:
            eth_scans.append(scan_eth_testnet(net, base, label, pub))
            time.sleep(0.1)

    btc_active = [s for s in btc_scans if s.get("tx_count", 0) > 0]
    btc_spends = [s for s in btc_scans if s.get("spend_txs", 0) > 0]
    btc_r = [s for s in btc_scans if s.get("r_hits")]
    eth_active = [s for s in eth_scans if s.get("has_activity")]

    report = {
        "aranyn_r": f"0x{ARANYN_R_HEX}",
        "offchain_z": f"0x{Z:064x}",
        "offchain_s": f"0x{S:064x}",
        "message": MESSAGE.decode(),
        "btc_derived": btc_derived,
        "btc_scans": btc_scans,
        "eth_addresses": eth_addrs,
        "eth_scans": eth_scans,
        "summary": {
            "btc_networks": list(NETWORKS),
            "eth_testnets": list(ETH_TESTNETS),
            "btc_variants_checked": len(btc_derived),
            "btc_with_tx_activity": len(btc_active),
            "btc_with_spends": len(btc_spends),
            "btc_r_hits": sum(len(s.get("r_hits", [])) for s in btc_scans),
            "eth_with_activity": len(eth_active),
        },
        "nonce_reuse_possible": bool(btc_r),
        "note": (
            "Testnet coins have no mainnet value. Duplicate-r on testnet would still "
            "recover the same secp256k1 private key (works on mainnet too)."
        ),
    }

    OUT_JSON.parent.mkdir(exist_ok=True)
    OUT_JSON.write_text(json.dumps(report, indent=2))

    lines = [
        "# Testnet Aranyn scan",
        "",
        f"Target r: `0x{ARANYN_R_HEX}`",
        "",
        "## Bitcoin testnet / signet",
        "",
    ]
    for net in NETWORKS:
        lines.append(f"### {net}")
        for d in btc_derived:
            if d["network"] == net:
                lines.append(f"- {d['label']} `{d['type']}` → `{d['address']}`")
        lines.append("")

    lines.extend(
        [
            "## Ethereum testnets (Sepolia, Holesky)",
            "",
            f"- block1_R → `{eth_addrs['block1_R']}`",
            f"- signer_P → `{eth_addrs['signer_P']}`",
            "",
            "## Results",
            "",
            f"- BTC variants checked: **{report['summary']['btc_variants_checked']}**",
            f"- BTC with any tx activity: **{report['summary']['btc_with_tx_activity']}**",
            f"- BTC with spends (signatures): **{report['summary']['btc_with_spends']}**",
            f"- BTC Aranyn r hits: **{report['summary']['btc_r_hits']}**",
            f"- ETH testnet accounts with activity: **{report['summary']['eth_with_activity']}**",
            "",
        ]
    )
    if btc_active:
        lines.append("### Active BTC testnet/signet addresses")
        for s in btc_active:
            lines.append(
                f"- `{s['address']}` ({s['network']}, {s['label']}) "
                f"txs={s['tx_count']} spends={s.get('spend_txs', 0)}"
            )
    else:
        lines.append("No activity on any derived Bitcoin testnet/signet address.")
    if eth_active:
        lines.append("")
        lines.append("### Active ETH testnet addresses")
        for s in eth_active:
            lines.append(f"- `{s['address']}` on {s['network']} txs={s.get('tx_count')}")
    else:
        lines.append("")
        lines.append("No activity on derived Ethereum testnet addresses.")
    lines.append("")
    lines.append(report["note"])
    OUT_MD.write_text("\n".join(lines))

    print(f"\nWrote {OUT_JSON} and {OUT_MD}", flush=True)
    print(
        f"BTC active={len(btc_active)} spends={len(btc_spends)} r_hits={report['summary']['btc_r_hits']}",
        flush=True,
    )
    print(f"ETH testnet active={len(eth_active)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
