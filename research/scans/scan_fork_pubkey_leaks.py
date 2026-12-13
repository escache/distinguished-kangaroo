#!/usr/bin/env python3
"""
Cross-fork public-key leak monitor for Bitcoin puzzle addresses.

Bitcoin forks (BSV, BCH, BTG, Dash, Litecoin, Dogecoin) share the same
secp256k1 key space but use different address prefixes.  If the holder of a
puzzle private key ever spends a UTXO on one of those forks, the public key
appears in the input scriptSig/witness.  This script polls the major public
explorers for such spends and, when found, writes the recovered pubkey to
``output/fork_pubkey_leaks.jsonl``.

Typical usage:

    python3 research/scans/scan_fork_pubkey_leaks.py --puzzles 71 --once --verbose
    python3 research/scans/scan_fork_pubkey_leaks.py --address-only --delay 0.5 --poll 600

The monitor is intentionally read-only: it never signs or broadcasts.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
import time
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

# Ensure repo packages are importable when invoked directly.
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT))

from kangaroo_solver.puzzle_db import PuzzleTarget, load_puzzles  # noqa: E402
from kangaroo_solver.secp256k1 import P, compress_pubkey, decompress_pubkey  # noqa: E402

BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
DEFAULT_OUT = REPO_ROOT / "output" / "fork_pubkey_leaks.jsonl"
DEFAULT_STATE = REPO_ROOT / "output" / "fork_pubkey_leaks_state.json"
CSV_PATH = REPO_ROOT / "data" / "puzzle_targets.csv"

# Network byte constants for UTXO chains with the same secp256k1 key space.
# The same Hash160 is encoded with the chain-specific version byte so that
# the puzzle address on the fork can be queried from public explorers.
NETWORK_PARAMS: dict[str, dict[str, Any]] = {
    "btc": {
        "name": "Bitcoin",
        "base58_version": 0x00,
        "client": "mempool",
        "base_url": "https://mempool.space/api",
    },
    "btctest": {
        "name": "Bitcoin Testnet",
        "base58_version": 0x6F,
        "client": "mempool",
        "base_url": "https://mempool.space/testnet/api",
    },
    "bsv": {
        "name": "Bitcoin SV",
        "base58_version": 0x00,
        "client": "whatsonchain_raw",
        "base_url": "https://api.whatsonchain.com/v1/bsv/main",
    },
    "btg": {
        "name": "Bitcoin Gold",
        "base58_version": 0x26,
        "client": "blockbook",
        "base_url": "https://btgexplorer.com/api",
    },
    "dash": {
        "name": "Dash",
        "base58_version": 0x4C,
        "client": "insight",
        "base_url": "https://insight.dash.org/insight-api",
    },
    "ltc": {
        "name": "Litecoin",
        "base58_version": 0x30,
        "client": "blockcypher",
        "base_url": "https://api.blockcypher.com/v1/ltc/main",
    },
    "doge": {
        "name": "Dogecoin",
        "base58_version": 0x1E,
        "client": "blockcypher",
        "base_url": "https://api.blockcypher.com/v1/doge/main",
    },
    "bch": {
        "name": "Bitcoin Cash",
        "base58_version": 0x00,
        "client": "bch2",
        "base_url": "https://explorer.bch2.org/api",
    },
}


@dataclass(frozen=True)
class PubkeyLeak:
    puzzle: int
    network: str
    network_address: str
    mainnet_address: str
    pubkey: str
    txid: str
    vin_index: int
    block_height: int | None
    discovered_at: str


@dataclass
class ScanState:
    seen: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    last_run: str = ""

    @classmethod
    def load(cls, path: Path) -> "ScanState":
        if not path.exists():
            return cls()
        try:
            data = json.loads(path.read_text())
        except json.JSONDecodeError:
            return cls()
        return cls(
            seen=data.get("seen", {}),
            last_run=data.get("last_run", ""),
        )

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2))

    def mark_seen(self, network: str, puzzle_number: int, txids: Iterable[str]) -> None:
        self.seen.setdefault(network, {}).setdefault(str(puzzle_number), [])
        seen_set = set(self.seen[network][str(puzzle_number)])
        for tx in txids:
            if tx not in seen_set:
                self.seen[network][str(puzzle_number)].append(tx)

    def new_txids(self, network: str, puzzle_number: int, txids: Iterable[str]) -> list[str]:
        seen = set(self.seen.get(network, {}).get(str(puzzle_number), []))
        return [tx for tx in txids if tx not in seen]


def base58_encode(payload: bytes) -> str:
    n = int.from_bytes(payload, "big")
    chars = []
    while n:
        n, r = divmod(n, 58)
        chars.append(BASE58_ALPHABET[r])
    pad = len(payload) - len(payload.lstrip(b"\x00"))
    return BASE58_ALPHABET[0] * pad + "".join(reversed(chars))


def base58_decode(s: str) -> bytes:
    n = 0
    for ch in s:
        n = n * 58 + BASE58_ALPHABET.index(ch)
    h = hex(n)[2:]
    if len(h) % 2:
        h = "0" + h
    pad = len(s) - len(s.lstrip("1"))
    return b"\x00" * pad + bytes.fromhex(h)


def hash160(data: bytes) -> bytes:
    return hashlib.new("ripemd160", hashlib.sha256(data).digest()).digest()


def hash256(data: bytes) -> bytes:
    return hashlib.sha256(hashlib.sha256(data).digest()).digest()


def p2pkh_script(h160: bytes) -> bytes:
    return b"\x76\xa9\x14" + h160 + b"\x88\xac"


def derive_address(h160: bytes, version: int) -> str:
    payload = bytes([version]) + h160
    return base58_encode(payload + hash256(payload)[:4])


def pubkey_to_hash160(pub: bytes) -> bytes:
    return hash160(pub)


def pubkey_to_address(pub: bytes, version: int = 0x00) -> str:
    return derive_address(pubkey_to_hash160(pub), version)


def validate_compressed_pubkey(pub: bytes) -> bool:
    if len(pub) != 33 or pub[0] not in (0x02, 0x03):
        return False
    try:
        decompress_pubkey(pub.hex())
        return True
    except Exception:
        return False


def validate_uncompressed_pubkey(pub: bytes) -> bool:
    if len(pub) != 65 or pub[0] != 0x04:
        return False
    try:
        x = int.from_bytes(pub[1:33], "big")
        y = int.from_bytes(pub[33:65], "big")
        return (y * y) % P == (pow(x, 3, P) + 7) % P
    except Exception:
        return False


def normalize_pubkey(pub: bytes) -> bytes | None:
    """Return a validated 33-byte compressed pubkey, or None."""
    if validate_compressed_pubkey(pub):
        return pub
    if validate_uncompressed_pubkey(pub):
        x = int.from_bytes(pub[1:33], "big")
        y = int.from_bytes(pub[33:65], "big")
        return bytes.fromhex(compress_pubkey((x, y)))
    return None


def get_json(url: str, retries: int = 4, delay: float = 1.0) -> Any:
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "fork-pubkey-monitor/1.0 (research)",
                "Accept": "application/json",
            })
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read())
        except Exception as e:
            last_err = e
            time.sleep(delay * (2**attempt + 1))
    raise last_err or RuntimeError(f"failed: {url}")


def get_text(url: str, retries: int = 4, delay: float = 1.0) -> str:
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": "fork-pubkey-monitor/1.0 (research)",
            })
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read().decode()
        except Exception as e:
            last_err = e
            time.sleep(delay * (2**attempt + 1))
    raise last_err or RuntimeError(f"failed: {url}")


def parse_pushes(data: bytes) -> Iterable[bytes]:
    """Yield every push in a Bitcoin script."""
    i = 0
    while i < len(data):
        op = data[i]
        i += 1
        if op <= 0x4B:
            length = op
        elif op == 0x4C:
            if i >= len(data):
                break
            length = data[i]
            i += 1
        elif op == 0x4D:
            if i + 2 > len(data):
                break
            length = struct.unpack("<H", data[i : i + 2])[0]
            i += 2
        elif op == 0x4E:
            if i + 4 > len(data):
                break
            length = struct.unpack("<I", data[i : i + 4])[0]
            i += 4
        else:
            continue
        if i + length > len(data):
            break
        yield data[i : i + length]
        i += length


def extract_pubkeys_from_scriptsig_hex(scriptsig_hex: str | None) -> Iterable[bytes]:
    if not scriptsig_hex:
        return
    try:
        data = bytes.fromhex(scriptsig_hex)
    except ValueError:
        return
    for push in parse_pushes(data):
        if len(push) == 33 and push[0] in (0x02, 0x03):
            yield push
        elif len(push) == 65 and push[0] == 0x04:
            yield push


def extract_pubkeys_from_witness(witness: list[str] | None) -> Iterable[bytes]:
    if not witness:
        return
    for item in witness:
        try:
            data = bytes.fromhex(item)
        except ValueError:
            continue
        if len(data) == 33 and data[0] in (0x02, 0x03):
            yield data
        elif len(data) == 65 and data[0] == 0x04:
            yield data


def maybe_pubkey_candidates(scriptsig_hex: str | None, witness: list[str] | None) -> list[bytes]:
    """Return unique validated compressed pubkeys from an input."""
    seen: set[bytes] = set()
    results: list[bytes] = []
    for pub in extract_pubkeys_from_scriptsig_hex(scriptsig_hex):
        norm = normalize_pubkey(pub)
        if norm and norm not in seen:
            seen.add(norm)
            results.append(norm)
    for pub in extract_pubkeys_from_witness(witness):
        norm = normalize_pubkey(pub)
        if norm and norm not in seen:
            seen.add(norm)
            results.append(norm)
    return results


def _vin_address_matches(vin: dict, target_network_addr: str, target_h160: bytes) -> bool:
    """Heuristically decide whether a vin spends the target address."""
    # Mempool / bch2 style: prevout includes the address.
    prev = vin.get("prevout") or {}
    if prev.get("scriptpubkey_address") == target_network_addr:
        return True
    # Blockbook / insight style: vin has an `addresses` list or single `addr`.
    addrs = vin.get("addresses") or []
    if isinstance(addrs, str):
        addrs = [addrs]
    if vin.get("addr") in (target_network_addr,):
        return True
    if target_network_addr in addrs:
        return True
    # Fallback: compare the prevout scriptPubKey hex to P2PKH for target.
    spk_hex = prev.get("scriptpubkey") or ""
    if spk_hex == p2pkh_script(target_h160).hex():
        return True
    return False


def _scriptsig_hex(vin: dict) -> str | None:
    ss = vin.get("scriptsig") or vin.get("scriptSig") or vin.get("script")
    if isinstance(ss, dict):
        ss = ss.get("hex") or ss.get("asm")
    return ss if isinstance(ss, str) else None


def _witness(vin: dict) -> list[str] | None:
    return vin.get("witness") or vin.get("txinwitness")


def mempool_tx_pubkeys(
    tx: dict, puzzle: PuzzleTarget, network_addr: str, network: str
) -> Iterable[PubkeyLeak]:
    target_h160 = bytes.fromhex(puzzle.hash160)
    for idx, vin in enumerate(tx.get("vin", [])):
        # We attempt to match any input pubkey to the target hash160.  This is
        # correct because P2PKH/P2WPKH inputs necessarily contain the public key
        # whose Hash160 locks the output.
        for pub in maybe_pubkey_candidates(_scriptsig_hex(vin), _witness(vin)):
            if pubkey_to_hash160(pub) == target_h160:
                yield PubkeyLeak(
                    puzzle=puzzle.number,
                    network=network,
                    network_address=network_addr,
                    mainnet_address=puzzle.address,
                    pubkey=pub.hex(),
                    txid=tx.get("txid", ""),
                    vin_index=idx,
                    block_height=tx.get("status", {}).get("block_height"),
                    discovered_at=datetime.now(timezone.utc).isoformat(),
                )


def mempool_history(base_url: str, addr: str, max_pages: int = 100) -> list[dict]:
    """Paginated mempool.space address tx fetcher; returns full tx objects."""
    txs: list[dict] = []
    url = f"{base_url}/address/{addr}/txs"
    for _ in range(max_pages):
        try:
            batch = get_json(url)
        except Exception:
            break
        if not batch:
            break
        for tx in batch:
            txs.append(tx)
        if len(batch) < 25:
            break
        url = f"{base_url}/address/{addr}/txs/chain/{batch[-1]['txid']}"
    return txs


# ---------------------------------------------------------------------------
# Raw-transaction parser for networks that only expose hex (BSV whatsonchain).
# ---------------------------------------------------------------------------

def read_varint(data: bytes, i: int) -> tuple[int, int]:
    b = data[i]
    i += 1
    if b < 0xFD:
        return b, i
    if b == 0xFD:
        return struct.unpack("<H", data[i : i + 2])[0], i + 2
    if b == 0xFE:
        return struct.unpack("<I", data[i : i + 4])[0], i + 4
    return struct.unpack("<Q", data[i : i + 8])[0], i + 8


def parse_raw_tx(hexstr: str) -> dict:
    """Parse a raw transaction enough to inspect vin pubkey leaks."""
    data = bytes.fromhex(hexstr)
    i = 0
    tx = {"version": int.from_bytes(data[i : i + 4], "little")}
    i += 4

    # Witness marker/flag
    inputs, i = read_varint(data, i)
    if inputs == 0x00 and len(data) > i and data[i] == 0x01:
        # segwit: flag 0x01
        i += 1
        inputs, i = read_varint(data, i)

    vins: list[dict] = []
    for _ in range(inputs):
        i += 32  # prev txid
        i += 4   # vout
        ss_len, i = read_varint(data, i)
        ss = data[i : i + ss_len].hex()
        i += ss_len
        seq = data[i : i + 4].hex()
        i += 4
        vins.append({"scriptsig": ss, "sequence": seq, "witness": []})

    # vout parsing (not required for pubkey extraction)
    outputs, i = read_varint(data, i)
    for _ in range(outputs):
        i += 8  # value
        spk_len, i = read_varint(data, i)
        i += spk_len

    # Append witness data for segwit transactions.
    if len(vins) != inputs:
        return tx
    try:
        # If we saw the segwit flag, witnesses follow outputs.
        # We don't have a reliable way to know that from the above heuristic
        # unless we tracked the flag.  For our use case P2PKH/P2WPKH is enough
        # when vin prevout is known elsewhere; raw hex parsing is mainly for BSV
        # which does not use segwit, so we skip witness here.
        pass
    except Exception:
        pass

    tx["vin"] = vins
    return tx


def whatsonchain_history(base_url: str, addr: str) -> list[str]:
    url = f"{base_url}/address/{addr}/history"
    data = get_json(url)
    return [x["tx_hash"] for x in data or []]


def whatsonchain_tx_pubkeys(base_url: str, txid: str, puzzle: PuzzleTarget, network_addr: str) -> list[PubkeyLeak]:
    url = f"{base_url}/tx/{txid}/hex"
    try:
        hexstr = get_text(url)
    except Exception:
        return []
    try:
        tx = parse_raw_tx(hexstr)
    except Exception:
        return []
    target_h160 = bytes.fromhex(puzzle.hash160)
    leaks: list[PubkeyLeak] = []
    for idx, vin in enumerate(tx.get("vin", [])):
        for pub in maybe_pubkey_candidates(vin.get("scriptsig"), None):
            if pubkey_to_hash160(pub) == target_h160:
                leaks.append(PubkeyLeak(
                    puzzle=puzzle.number,
                    network="bsv",
                    network_address=network_addr,
                    mainnet_address=puzzle.address,
                    pubkey=pub.hex(),
                    txid=txid,
                    vin_index=idx,
                    block_height=None,
                    discovered_at=datetime.now(timezone.utc).isoformat(),
                ))
    return leaks


# ---------------------------------------------------------------------------
# Blockbook-style clients (BTG explorer, BCH2, insight).
# ---------------------------------------------------------------------------

def blockbook_history(base_url: str, addr: str) -> list[str]:
    # Blockbook /api/address/{addr} defaults to a list of txids.
    txids: list[str] = []
    page = 1
    while True:
        url = f"{base_url}/address/{addr}?page={page}&pageSize=1000"
        try:
            data = get_json(url)
        except Exception:
            break
        if not isinstance(data, dict):
            break
        for txid in data.get("transactions", data.get("txids", [])):
            txids.append(txid)
        if data.get("page", page) >= data.get("totalPages", 1):
            break
        page += 1
        if page > 10:
            break
    return txids


def blockbook_tx_pubkeys(base_url: str, txid: str, puzzle: PuzzleTarget, network_addr: str, network: str) -> list[PubkeyLeak]:
    url = f"{base_url}/tx/{txid}"
    try:
        tx = get_json(url)
    except Exception:
        return []
    target_h160 = bytes.fromhex(puzzle.hash160)
    leaks: list[PubkeyLeak] = []
    for idx, vin in enumerate(tx.get("vin", [])):
        if not _vin_address_matches(vin, network_addr, target_h160):
            continue
        for pub in maybe_pubkey_candidates(_scriptsig_hex(vin), _witness(vin)):
            if pubkey_to_hash160(pub) == target_h160:
                leaks.append(PubkeyLeak(
                    puzzle=puzzle.number,
                    network=network,
                    network_address=network_addr,
                    mainnet_address=puzzle.address,
                    pubkey=pub.hex(),
                    txid=txid,
                    vin_index=idx,
                    block_height=tx.get("blockheight"),
                    discovered_at=datetime.now(timezone.utc).isoformat(),
                ))
    return leaks


def insight_history(base_url: str, addr: str) -> list[str]:
    url = f"{base_url}/addr/{addr}"
    try:
        data = get_json(url)
    except Exception:
        return []
    return list(data.get("transactions", []))


def insight_tx_pubkeys(base_url: str, txid: str, puzzle: PuzzleTarget, network_addr: str, network: str) -> list[PubkeyLeak]:
    url = f"{base_url}/tx/{txid}"
    try:
        tx = get_json(url)
    except Exception:
        return []
    target_h160 = bytes.fromhex(puzzle.hash160)
    leaks: list[PubkeyLeak] = []
    for idx, vin in enumerate(tx.get("vin", [])):
        if not _vin_address_matches(vin, network_addr, target_h160):
            continue
        for pub in maybe_pubkey_candidates(_scriptsig_hex(vin), _witness(vin)):
            if pubkey_to_hash160(pub) == target_h160:
                leaks.append(PubkeyLeak(
                    puzzle=puzzle.number,
                    network=network,
                    network_address=network_addr,
                    mainnet_address=puzzle.address,
                    pubkey=pub.hex(),
                    txid=txid,
                    vin_index=idx,
                    block_height=tx.get("blockheight"),
                    discovered_at=datetime.now(timezone.utc).isoformat(),
                ))
    return leaks


# ---------------------------------------------------------------------------
# Blockcypher client (Litecoin, Dogecoin, Dash).
# ---------------------------------------------------------------------------

def blockcypher_history(base_url: str, addr: str) -> list[tuple[str, int]]:
    """Return (txid, block_height) pairs; paginate with `before` block height."""
    results: list[tuple[str, int]] = []
    before: int | None = None
    for _ in range(20):
        url = f"{base_url}/addrs/{addr}/full?limit=50"
        if before is not None:
            url += f"&before={before}"
        try:
            data = get_json(url)
        except Exception:
            break
        txs = data.get("txs", [])
        for tx in txs:
            results.append((tx.get("hash"), tx.get("block_height")))
        if not data.get("hasMore"):
            break
        if txs and txs[-1].get("block_height"):
            before = txs[-1]["block_height"]
        else:
            break
    return results


def blockcypher_tx_pubkeys(base_url: str, txid: str, puzzle: PuzzleTarget, network_addr: str, network: str) -> list[PubkeyLeak]:
    # /txs/{txid} endpoint; ensure we have the raw-ish data because /addrs/full
    # already returned inputs but not always the full script.  Use the existing
    # full endpoint for the tx hash.
    url = f"{base_url}/txs/{txid}"
    try:
        tx = get_json(url)
    except Exception:
        return []
    target_h160 = bytes.fromhex(puzzle.hash160)
    leaks: list[PubkeyLeak] = []
    for idx, inp in enumerate(tx.get("inputs", [])):
        addrs = inp.get("addresses") or []
        if network_addr not in addrs:
            continue
        for pub in maybe_pubkey_candidates(inp.get("script"), None):
            if pubkey_to_hash160(pub) == target_h160:
                leaks.append(PubkeyLeak(
                    puzzle=puzzle.number,
                    network=network,
                    network_address=network_addr,
                    mainnet_address=puzzle.address,
                    pubkey=pub.hex(),
                    txid=txid,
                    vin_index=idx,
                    block_height=tx.get("block_height"),
                    discovered_at=datetime.now(timezone.utc).isoformat(),
                ))
    return leaks


# ---------------------------------------------------------------------------
# Unified scan dispatch.
# ---------------------------------------------------------------------------

def scan_network(
    network: str,
    puzzles: list[PuzzleTarget],
    state: ScanState,
    out_path: Path,
    delay: float,
    verbose: bool,
) -> None:
    params = NETWORK_PARAMS[network]
    client = params["client"]
    base_url = params["base_url"]
    version = params["base58_version"]

    for puzzle in puzzles:
        network_addr = derive_address(bytes.fromhex(puzzle.hash160), version)
        try:
            if client == "mempool":
                mempool_txs = mempool_history(base_url, network_addr)
                txids = [tx["txid"] for tx in mempool_txs]
            elif client == "whatsonchain_raw":
                txids = whatsonchain_history(base_url, network_addr)
            elif client == "blockbook":
                txids = blockbook_history(base_url, network_addr)
            elif client == "insight":
                txids = insight_history(base_url, network_addr)
            elif client == "blockcypher":
                pairs = blockcypher_history(base_url, network_addr)
                txids = [txid for txid, _ in pairs]
            elif client == "bch2":
                txids = []  # stub; reliable BCH API unavailable
                if verbose:
                    print(f"  [{network}] BCH scanning disabled (no reliable public API)")
            else:
                txids = []

            new_txids = state.new_txids(network, puzzle.number, txids)
            if verbose:
                print(f"  [{network}] puzzle {puzzle.number} {network_addr}: {len(new_txids)} new / {len(txids)} total txids")

            leaks: list[PubkeyLeak] = []
            if client == "mempool":
                new_txids_set = set(new_txids)
                for tx in mempool_txs:
                    if tx["txid"] in new_txids_set:
                        leaks.extend(mempool_tx_pubkeys(tx, puzzle, network_addr, network))
                    time.sleep(delay)
            else:
                for txid in new_txids:
                    if client == "whatsonchain_raw":
                        leaks.extend(whatsonchain_tx_pubkeys(base_url, txid, puzzle, network_addr))
                    elif client == "blockbook":
                        leaks.extend(blockbook_tx_pubkeys(base_url, txid, puzzle, network_addr, network))
                    elif client == "insight":
                        leaks.extend(insight_tx_pubkeys(base_url, txid, puzzle, network_addr, network))
                    elif client == "blockcypher":
                        leaks.extend(blockcypher_tx_pubkeys(base_url, txid, puzzle, network_addr, network))
                    time.sleep(delay)

            for leak in leaks:
                _emit_leak(leak, out_path, puzzle.has_pubkey)

            state.mark_seen(network, puzzle.number, txids)
        except Exception as e:
            if verbose:
                print(f"  [{network}] puzzle {puzzle.number} {network_addr}: {e}")


def _emit_leak(leak: PubkeyLeak, out_path: Path, has_pubkey: bool) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("a") as f:
        f.write(json.dumps(asdict(leak)) + "\n")
    if has_pubkey:
        print(
            f"  spend from puzzle {leak.puzzle} on {leak.network} "
            f"(pubkey already in CSV; txid {leak.txid} vin {leak.vin_index})"
        )
    else:
        print(f"\n*** PUBKEY LEAK: puzzle {leak.puzzle} on {leak.network} ***")
        print(f"  address: {leak.mainnet_address}")
        print(f"  pubkey:  {leak.pubkey}")
        print(f"  txid:    {leak.txid}")
        print(f"  vin:     {leak.vin_index}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--puzzles", default="", help="Comma-separated puzzle numbers (e.g. 71,140).")
    ap.add_argument("--address-only", action="store_true", help="Scan every puzzle that has no pubkey and is unsolved.")
    ap.add_argument("--all", dest="all_puzzles", action="store_true", help="Scan all puzzles in the CSV.")
    ap.add_argument("--networks", default="btc,btctest,bsv,btg,dash,ltc,doge", help="Comma-separated fork networks to monitor.")
    ap.add_argument("--delay", type=float, default=0.2, help="Seconds between API requests.")
    ap.add_argument("--poll", type=int, default=0, help="If >0, loop every N seconds.")
    ap.add_argument("--once", action="store_true", help="Run one scan and exit (same as --poll 0).")
    ap.add_argument("--output", default=str(DEFAULT_OUT), help="Path to JSONL leak file.")
    ap.add_argument("--state", default=str(DEFAULT_STATE), help="Path to scan state JSON.")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    puzzles = load_puzzles(CSV_PATH)
    if args.address_only:
        selected = [p for p in puzzles if not p.has_pubkey and not p.solved]
    elif args.puzzles:
        keep = {int(x) for x in args.puzzles.split(",") if x.strip()}
        selected = [p for p in puzzles if p.number in keep]
    elif args.all_puzzles:
        selected = puzzles
    else:
        # Default: scan every address-only (pubkey-hidden) puzzle target.
        selected = [p for p in puzzles if not p.has_pubkey and not p.solved]

    if not selected:
        print("No puzzle targets selected.", file=sys.stderr)
        return 1

    networks = [n.strip() for n in args.networks.split(",") if n.strip()]
    unknown = set(networks) - set(NETWORK_PARAMS)
    if unknown:
        print(f"Unknown networks: {unknown}", file=sys.stderr)
        return 1

    out_path = Path(args.output)
    state_path = Path(args.state)
    state = ScanState.load(state_path)

    while True:
        state.last_run = datetime.now(timezone.utc).isoformat()
        for network in networks:
            if args.verbose:
                print(f"\n[scanning {NETWORK_PARAMS[network]['name']}]")
            scan_network(network, selected, state, out_path, args.delay, args.verbose)
            if args.poll or not args.once:
                time.sleep(args.delay)
        state.save(state_path)
        if args.once or not args.poll:
            break
        if args.verbose:
            print(f"\nSleeping {args.poll}s until next poll...")
        time.sleep(args.poll)

    print(f"\nDone. State saved to {state_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
