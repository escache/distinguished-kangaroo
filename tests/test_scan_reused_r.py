"""Tests for research/scans/scan_reused_r.py nonce reuse recovery."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

from kangaroo_solver.secp256k1 import G, N, compress_pubkey, scalar_mul

REPO = Path(__file__).resolve().parents[1]
SCAN = REPO / "research/scans/scan_reused_r.py"


def _load_scan():
    spec = importlib.util.spec_from_file_location("scan_reused_r", SCAN)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["scan_reused_r"] = mod
    spec.loader.exec_module(mod)
    return mod


scan = _load_scan()


def _synthetic_reuse_pair(d: int = 1, k: int = 987_654_321) -> tuple[dict, dict, str]:
    pt = scalar_mul(k, G)
    assert pt is not None
    r = pt[0] % N
    pub_pt = scalar_mul(d, G)
    assert pub_pt is not None
    pub = compress_pubkey(pub_pt)
    z1 = 0xDEADBEEF
    z2 = 0xCAFEBABE
    s1 = (pow(k, -1, N) * (z1 + r * d)) % N
    s2 = (pow(k, -1, N) * (z2 + r * d)) % N
    base = {"pubkey": pub, "r": hex(r)}
    sig1 = {**base, "s": hex(s1), "z": hex(z1)}
    sig2 = {**base, "s": hex(s2), "z": hex(z2)}
    return sig1, sig2, pub


def test_recover_key_from_reuse_synthetic() -> None:
    sig1, sig2, pub = _synthetic_reuse_pair(d=1)
    d = scan.recover_key_from_reuse(sig1, sig2)
    assert d == 1
    assert scan.verify_recovered_key(d, pub)


def test_parse_sig_blob_witness_style() -> None:
    sig1, _, _ = _synthetic_reuse_pair()
    # Rebuild minimal DER + sighash byte as witness would store
    r = int(sig1["r"], 16)
    s = int(sig1["s"], 16)
    r_bytes = r.to_bytes((r.bit_length() + 7) // 8, "big")
    s_bytes = s.to_bytes((s.bit_length() + 7) // 8, "big")
    der = (
        bytes([0x30, 4 + len(r_bytes) + len(s_bytes), 0x02, len(r_bytes)])
        + r_bytes
        + bytes([0x02, len(s_bytes)])
        + s_bytes
        + bytes([0x01])
    )
    parsed = scan.parse_sig_blob(der.hex())
    assert parsed is not None
    assert parsed[0] == r
    assert parsed[1] == s
    assert parsed[2] == 1


def test_analyze_groups_same_r() -> None:
    from research.harvest.harvest_early_coinbase_sigs import SigRecord, analyze

    sig1, sig2, pub = _synthetic_reuse_pair(d=42)
    r = sig1["r"]
    recs = [
        SigRecord(
            mined_block=0,
            pubkey=pub,
            address="1Test",
            txid="aa" * 32,
            vin=0,
            block_height=1,
            r=r,
            s=sig1["s"],
            z=sig1["z"],
            sighash_type=1,
            prev_txid="bb" * 32,
            prev_vout=0,
        ),
        SigRecord(
            mined_block=0,
            pubkey=pub,
            address="1Test",
            txid="cc" * 32,
            vin=0,
            block_height=2,
            r=r,
            s=sig2["s"],
            z=sig2["z"],
            sighash_type=1,
            prev_txid="dd" * 32,
            prev_vout=0,
        ),
    ]
    result = analyze(recs)
    assert len(result["nonce_reuse"]) == 1
    assert result["nonce_reuse"][0]["count"] == 2
    assert len(result["recovered_keys"]) >= 1
    d = int(result["recovered_keys"][0]["d_hex"], 16)
    assert d == 42


def test_addresses_from_file(tmp_path: Path) -> None:
    p = tmp_path / "addrs.txt"
    p.write_text("# comment\n1Foo\n\n1Bar\n")
    assert scan.addresses_from_file(p) == ["1Foo", "1Bar"]


def test_address_from_vin_p2pk_prevout() -> None:
    spk = "410411db93e1dcdb8a016b49840f8c53bc1eb68a382e97b1482ecad7b148a6909a5cb2e0eaddfb84ccf9744464f82e160bfa9b8b64f9d4c03f999b8643f656b412a3ac"
    vin = {"prevout": {"scriptpubkey": spk}}
    assert scan.address_from_vin(vin) == "13KiMqUJ7xD6MhUD2k7mKEoZMHDP9HdWwW"


def test_priv_to_wif_puzzle1() -> None:
    wif = scan.priv_to_wif(1, compressed=True)
    assert wif.startswith("K") or wif.startswith("L")
