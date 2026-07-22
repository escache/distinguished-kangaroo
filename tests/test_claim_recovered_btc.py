"""Tests for scripts/claim_recovered_btc.py fee policy and claim helpers."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "claim_recovered_btc.py"


def _load_claim():
    spec = importlib.util.spec_from_file_location("claim_recovered_btc", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["claim_recovered_btc"] = mod
    spec.loader.exec_module(mod)
    return mod


claim = _load_claim()


def test_destination_bech32_decodes_to_p2wpkh():
    hrp, ver, prog = claim.bech32_decode(claim.DEFAULT_DESTINATION)
    assert hrp == "bc"
    assert ver == 0
    assert len(prog) == 20
    spk = claim.address_to_scriptpubkey(claim.DEFAULT_DESTINATION)
    assert spk == b"\x00\x14" + prog


def test_puzzle1_address_derivation():
    # Puzzle #1 private key = 1
    addrs = claim.derive_addresses(1)
    assert addrs.p2pkh_compressed == "1BgGZ9tcN4rm9KBzDn7KprQz87SZ26SAMH"
    assert addrs.p2pkh_uncompressed == "1EHNa6Q4Jz2uvNExL497mE43ikXhwF6kZm"
    assert addrs.p2wpkh.startswith("bc1q")


def test_fee_plan_uses_fast_rate_when_under_cap():
    # 10 BTC total, small tx → fee is rate*vsize, well under 10%
    total = 1_000_000_000  # 10 BTC in sats
    vsize = 200
    plan = claim.plan_fee(total, vsize, target_sat_vb=50)
    assert plan.fee_sats == 50 * 200
    assert plan.fee_sats <= int(total * 0.10)
    assert plan.capped is False
    assert plan.output_sats == total - plan.fee_sats


def test_fee_plan_caps_at_ten_percent():
    # Tiny UTXO + huge target rate → must cap at 10%
    total = 10_000  # 0.0001 BTC
    vsize = 200
    plan = claim.plan_fee(total, vsize, target_sat_vb=10_000)
    assert plan.fee_sats == int(total * 0.10)
    assert plan.capped is True
    assert plan.output_sats == total - plan.fee_sats
    assert plan.fee_sats / total <= 0.10 + 1e-12


def test_fee_plan_rejects_dust_under_cap():
    # Below dust threshold: cannot create a standard P2WPKH output under the cap.
    with pytest.raises(ValueError, match="too small"):
        claim.plan_fee(200, vsize=200, target_sat_vb=100)


def test_signed_legacy_sweep_structure():
    addrs = claim.derive_addresses(1)
    utxos = [
        claim.Utxo(
            txid="00" * 32,
            vout=0,
            value=1_000_000,
            script_hex=claim.script_p2pkh(addrs.hash160_compressed).hex(),
            address=addrs.p2pkh_compressed,
            kind="p2pkh",
        )
    ]
    vsize = claim.estimate_legacy_p2pkh_vsize(1, 1)
    plan = claim.plan_fee(1_000_000, vsize, target_sat_vb=20)
    raw = claim.build_signed_tx(
        1, addrs, utxos, claim.DEFAULT_DESTINATION, plan
    )
    assert isinstance(raw, bytes)
    assert len(raw) > 100
    # version 2, no witness marker for pure legacy
    assert raw[:4] == b"\x02\x00\x00\x00"
    assert raw[4:6] != b"\x00\x01"
    txid = claim._txid_from_raw(raw, has_witness=False)
    assert len(txid) == 64
    # output value encodes plan.output_sats
    # Find value after vin — simpler: fee = total - output
    assert plan.output_sats + plan.fee_sats == 1_000_000
    assert plan.fee_sats / 1_000_000 <= 0.10


def test_parse_privkey_hex_and_file(tmp_path: Path):
    assert claim.parse_privkey("01") == 1
    assert claim.parse_privkey("0x10") == 16
    p = tmp_path / "SOLVED.txt"
    p.write_text("private_key=0000000000000000000000000000000000000000000000000000000000000003\n")
    assert claim.load_privkey_from_file(p) == 3
