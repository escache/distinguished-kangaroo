#!/usr/bin/env python3
"""Harvest ECDSA signatures from spent early 50 BTC coinbase keys; detect weak patterns."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import time
import urllib.request
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

from kangaroo_solver.secp256k1 import N

BASE = "https://mempool.space/api"
P2PK_RE = re.compile(r"41(04[0-9a-f]{128}|02[0-9a-f]{64}|03[0-9a-f]{64})ac", re.I)
BLOCK1_R = 0x96B538E853519C726A2C91E61EC11600AE1390813A627C66FB8BE7947BE63C52
ARANYN_R = BLOCK1_R
SIGNER_PUB = "03fb92f331409229835e8b30574e5da41cdb5a5f6340f36568d64d0415d67f5733"


def get_json(url: str, retries: int = 5):
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "sig-harvest/1.0"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.loads(r.read())
        except Exception:
            if i == retries - 1:
                raise
            time.sleep(2**i)


def ripemd160(b: bytes) -> bytes:
    return hashlib.new("ripemd160", b).digest()


def p2pkh(pub_c: str) -> str:
    h160 = ripemd160(hashlib.sha256(bytes.fromhex(pub_c)).digest())
    versioned = b"\x00" + h160
    checksum = hashlib.sha256(hashlib.sha256(versioned).digest()).digest()[:4]
    payload = versioned + checksum
    alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
    n = int.from_bytes(payload, "big")
    chars = []
    while n:
        n, r = divmod(n, 58)
        chars.append(alphabet[r])
    pad = len(payload) - len(payload.lstrip(b"\x00"))
    return alphabet[0] * pad + "".join(reversed(chars))


def normalize_pubkey_from_script(script: str) -> str | None:
    m = P2PK_RE.search(script or "")
    if not m:
        return None
    raw = m.group(1).lower()
    if raw.startswith("04"):
        x = raw[2:66]
        y = int(raw[66:130], 16)
        return ("02" if y % 2 == 0 else "03") + x
    return raw


def parse_der_sig(scriptsig_hex: str) -> tuple[int, int, int] | None:
    """Return (r, s, sighash_type) from legacy scriptsig."""
    try:
        data = bytes.fromhex(scriptsig_hex)
    except ValueError:
        return None
    if not data:
        return None
    # skip push opcode for sig
    i = 0
    if data[i] <= 0x4B:
        ln = data[i]
        i += 1
    elif data[i] == 0x4C:
        ln = data[i + 1]
        i += 2
    else:
        return None
    der = data[i : i + ln]
    if not der or der[0] != 0x30:
        return None
    sighash = der[-1]
    body = der[:-1]
    pos = 2
    if body[pos] != 0x02:
        return None
    pos += 1
    rlen = body[pos]
    pos += 1
    r = int.from_bytes(body[pos : pos + rlen], "big")
    pos += rlen
    if body[pos] != 0x02:
        return None
    pos += 1
    slen = body[pos]
    pos += 1
    s = int.from_bytes(body[pos : pos + slen], "big")
    return r, s, sighash


def pubkey_from_scriptsig(scriptsig_hex: str) -> str | None:
    try:
        data = bytes.fromhex(scriptsig_hex)
    except ValueError:
        return None
    # last push is pubkey (33 or 65 bytes)
    i = 0
    sig_end = 0
    while i < len(data):
        op = data[i]
        if op <= 0x4B:
            ln = op
            i += 1
        elif op == 0x4C:
            ln = data[i + 1]
            i += 2
        else:
            break
        sig_end = i + ln
        i = sig_end
    if i >= len(data):
        return None
    op = data[i]
    if op <= 0x4B:
        ln = op
        i += 1
    elif op == 0x4C:
        ln = data[i + 1]
        i += 2
    else:
        return None
    pub = data[i : i + ln].hex()
    if pub.startswith("04") and len(pub) == 130:
        x = pub[2:66]
        y = int(pub[66:130], 16)
        return ("02" if y % 2 == 0 else "03") + x
    if len(pub) == 66:
        return pub
    return None


def serialize_varint(n: int) -> bytes:
    if n < 0xFD:
        return bytes([n])
    if n <= 0xFFFF:
        return b"\xfd" + struct.pack("<H", n)
    if n <= 0xFFFFFFFF:
        return b"\xfe" + struct.pack("<I", n)
    return b"\xff" + struct.pack("<Q", n)


def serialize_outpoint(txid_hex: str, vout: int) -> bytes:
    txid = bytes.fromhex(txid_hex)[::-1]
    return txid + struct.pack("<I", vout)


def script_bytes(script_hex: str) -> bytes:
    s = bytes.fromhex(script_hex)
    return serialize_varint(len(s)) + s


def legacy_sighash(tx: dict, vin_index: int, script_pubkey_hex: str, sighash_type: int = 1) -> int:
    """Bitcoin legacy SIGHASH_ALL (type 1)."""
    version = struct.pack("<I", tx.get("version", 1))

    ins = []
    for j, vin in enumerate(tx["vin"]):
        if j == vin_index:
            script = script_pubkey_hex
        else:
            script = ""
        ins.append(
            serialize_outpoint(vin["txid"], vin["vout"])
            + script_bytes(script)
            + struct.pack("<I", vin.get("sequence", 0xFFFFFFFF))
        )
    vin_blob = serialize_varint(len(ins)) + b"".join(ins)

    outs = []
    for vo in tx["vout"]:
        spk = vo.get("scriptpubkey") or ""
        outs.append(struct.pack("<Q", vo["value"]) + script_bytes(spk))
    vout_blob = serialize_varint(len(outs)) + b"".join(outs)

    locktime = struct.pack("<I", tx.get("locktime", 0))
    payload = version + vin_blob + vout_blob + locktime + struct.pack("<I", sighash_type)
    return int.from_bytes(hashlib.sha256(hashlib.sha256(payload).digest()).digest(), "big")


@dataclass
class SigRecord:
    mined_block: int
    pubkey: str
    address: str
    txid: str
    vin: int
    block_height: int | None
    r: str
    s: str
    z: str
    sighash_type: int
    prev_txid: str
    prev_vout: int


def address_txs(address: str, max_txs: int = 50) -> list[dict]:
    txs: list[dict] = []
    url = f"{BASE}/address/{address}/txs"
    while url and len(txs) < max_txs:
        batch = get_json(url)
        if not batch:
            break
        txs.extend(batch)
        if len(batch) < 25:
            break
        last = batch[-1]["txid"]
        url = f"{BASE}/address/{address}/txs/chain/{last}"
        time.sleep(0.12)
    return txs[:max_txs]


def output_pubkey(script: str) -> str | None:
    return normalize_pubkey_from_script(script)


def recover_key_from_reuse(sig1: dict, sig2: dict) -> int | None:
    """Given two signatures with same r and same pubkey, recover d."""
    if sig1["pubkey"].lower() != sig2["pubkey"].lower():
        return None
    r = int(sig1["r"], 16)
    s1, s2 = int(sig1["s"], 16), int(sig2["s"], 16)
    z1, z2 = int(sig1["z"], 16), int(sig2["z"], 16)
    if s1 == s2 or z1 == z2:
        return None
    try:
        k = ((z1 - z2) * pow(s1 - s2, -1, N)) % N
        d = ((s1 * k - z1) * pow(r, -1, N)) % N
        return d
    except Exception:
        return None


def harvest_wallet(entry: dict, max_txs: int = 40) -> list[SigRecord]:
    pub = entry.get("pubkey_compressed") or ""
    if not pub:
        return []
    addr = entry.get("p2pkh_address") or p2pkh(pub)
    mined = entry["block"]
    coinbase_txid = entry.get("coinbase_txid", "")
    records: list[SigRecord] = []
    seen: set[tuple[str, int]] = set()
    prev_cache: dict[str, dict] = {}

    def prev_tx(txid: str) -> dict:
        if txid not in prev_cache:
            prev_cache[txid] = get_json(f"{BASE}/tx/{txid}")
        return prev_cache[txid]

    def vin_spends_our_key(vin: dict) -> bool:
        """True only if prevout is locked to this wallet's pubkey."""
        try:
            ptx = prev_tx(vin["txid"])
            vo = ptx["vout"][vin["vout"]]
            spk = vo.get("scriptpubkey") or ""
            out_pub = output_pubkey(spk)
            if out_pub and out_pub.lower() == pub.lower():
                return True
            # P2PKH match
            if vo.get("scriptpubkey_address") == addr:
                return True
            if vin["txid"] == coinbase_txid and vin["vout"] == 0:
                return True
        except Exception:
            return False
        return False

    def process_tx(tx: dict):
        for vi, vin in enumerate(tx.get("vin", [])):
            if vin.get("is_coinbase"):
                continue
            if not vin_spends_our_key(vin):
                continue
            ss = vin.get("scriptsig") or ""
            if not ss:
                continue
            parsed = parse_der_sig(ss)
            if not parsed:
                continue
            r, s, stype = parsed
            key = (tx["txid"], vi)
            if key in seen:
                continue
            seen.add(key)
            prev_txid = vin["txid"]
            prev_vout = vin["vout"]
            try:
                prev_vo = prev_tx(prev_txid)["vout"][prev_vout]
                spk = prev_vo.get("scriptpubkey") or ""
                z = legacy_sighash(tx, vi, spk, stype)
            except Exception:
                z = 0
            records.append(
                SigRecord(
                    mined_block=mined,
                    pubkey=pub,
                    address=addr,
                    txid=tx["txid"],
                    vin=vi,
                    block_height=tx.get("status", {}).get("block_height"),
                    r=hex(r),
                    s=hex(s),
                    z=hex(z) if z else "0x0",
                    sighash_type=stype,
                    prev_txid=prev_txid,
                    prev_vout=prev_vout,
                )
            )

    if entry.get("spent_txid"):
        try:
            process_tx(get_json(f"{BASE}/tx/{entry['spent_txid']}"))
        except Exception:
            pass
    try:
        for tx in address_txs(addr, max_txs=max_txs):
            process_tx(tx)
            time.sleep(0.08)
    except Exception:
        pass
    return records


def analyze(records: list[SigRecord]) -> dict:
    by_r: dict[str, list[SigRecord]] = defaultdict(list)
    by_pubkey: dict[str, list[SigRecord]] = defaultdict(list)
    for rec in records:
        r_key = rec.r.lower()
        by_r[r_key].append(rec)
        by_pubkey[rec.pubkey.lower()].append(rec)

    reuse = []
    for r, group in by_r.items():
        if len(group) < 2:
            continue
        pubs = {g.pubkey for g in group}
        reuse.append(
            {
                "r": r,
                "count": len(group),
                "pubkeys": sorted(pubs),
                "cross_wallet": len(pubs) > 1,
                "txids": [g.txid for g in group],
                "mined_blocks": sorted({g.mined_block for g in group}),
            }
        )

    block1_r_hits = [asdict(r) for r in records if int(r.r, 16) == BLOCK1_R]
    low_r = [asdict(r) for r in records if int(r.r, 16).bit_length() < 240]
    low_s = [asdict(r) for r in records if int(r.s, 16).bit_length() < 240]

    # pairwise same-r across wallets is in reuse with cross_wallet
    recovered = []
    for r, group in by_r.items():
        if len(group) < 2:
            continue
        by_pk = defaultdict(list)
        for g in group:
            by_pk[g.pubkey.lower()].append(g)
        for pk, pg in by_pk.items():
            if len(pg) < 2:
                continue
            for i in range(len(pg)):
                for j in range(i + 1, len(pg)):
                    d = recover_key_from_reuse(asdict(pg[i]), asdict(pg[j]))
                    if d:
                        recovered.append(
                            {
                                "r": r,
                                "pubkey": pk,
                                "mined_block": pg[i].mined_block,
                                "d_hex": hex(d),
                                "txids": [pg[i].txid, pg[j].txid],
                            }
                        )

    return {
        "total_signatures": len(records),
        "unique_pubkeys": len(by_pubkey),
        "unique_r": len(by_r),
        "nonce_reuse": reuse,
        "recovered_keys": recovered,
        "block1_r_hits": block1_r_hits,
        "low_bit_r_count": len(low_r),
        "low_bit_s_count": len(low_s),
        "low_bit_r_sample": low_r[:10],
        "per_wallet_counts": {k: len(v) for k, v in sorted(by_pubkey.items(), key=lambda x: -len(x[1]))[:15]},
        "signatures_per_mined_block": defaultdict(int),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("-i", "--input", type=Path, default=Path("output/early_50btc_spent_scan.json"))
    ap.add_argument("-o", "--output", type=Path, default=Path("output/early_coinbase_sig_harvest.json"))
    ap.add_argument("--max-txs", type=int, default=35, help="Max txs per address to scan")
    ap.add_argument("--wallet-limit", type=int, default=29, help="Max wallets (0=all)")
    args = ap.parse_args()

    scan = json.loads(args.input.read_text())
    wallets = scan.get("spent_enriched", scan["spent"])
    if args.wallet_limit:
        wallets = wallets[: args.wallet_limit]

    all_records: list[SigRecord] = []
    for i, w in enumerate(wallets):
        print(f"harvest {i+1}/{len(wallets)} block {w['block']}", flush=True)
        if not w.get("pubkey_compressed"):
            sh = ""
            try:
                tx = get_json(f"{BASE}/tx/{w['coinbase_txid']}")
                pub = normalize_pubkey_from_script(tx["vout"][0].get("scriptpubkey", ""))
                if pub:
                    w["pubkey_compressed"] = pub
                    w["p2pkh_address"] = p2pkh(pub)
            except Exception:
                pass
        recs = harvest_wallet(w, max_txs=args.max_txs)
        all_records.extend(recs)
        print(f"  -> {len(recs)} sigs (total {len(all_records)})", flush=True)
        time.sleep(0.15)

    analysis = analyze(all_records)
    analysis["signatures_per_mined_block"] = dict(
        sorted({r.mined_block: sum(1 for x in all_records if x.mined_block == r.mined_block) for r in all_records}.items())
    )

    out = {
        "summary": {
            "wallets_scanned": len(wallets),
            "total_signatures": len(all_records),
            "nonce_reuse_groups": len(analysis["nonce_reuse"]),
            "cross_wallet_reuse": sum(1 for x in analysis["nonce_reuse"] if x["cross_wallet"]),
            "block1_r_hits": len(analysis["block1_r_hits"]),
        },
        "analysis": analysis,
        "signatures": [asdict(r) for r in all_records],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(out, indent=2))
    print(json.dumps(out["summary"], indent=2))


if __name__ == "__main__":
    main()
