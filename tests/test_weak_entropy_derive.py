"""Tests for Milk Sad / weak-entropy address derivation."""

from weak_entropy_cluster import cluster_candidates
from weak_entropy_prng import libbitcoin_v36_entropy, mt19937_bytes_pure, verify_milksad_test_vector
from weak_entropy_wallet import b58check, b58encode, milksad_addresses, raw_entropy_p2pkh

from derive_milksad_addresses import derive_seed_rows


def test_milksad_seed0_test_vector():
    assert verify_milksad_test_vector()


def test_milksad_seed0_mnemonic_and_bip44():
    addrs = milksad_addresses(0)
    assert addrs["mnemonic_prefix"] == "milk sad wage"
    assert addrs["bip44_p2pkh"].startswith("1")
    assert addrs["bip49_p2sh"].startswith("3")
    assert addrs["bip84_bech32"].startswith("bc1")


def test_milksad_ffffffff_known_funded_address():
    addrs = milksad_addresses(0xFFFFFFFF)
    assert addrs["bip44_p2pkh"] == "1HQR3nKaDahAFrPHMoDVdWiMNFGFb7cHA5"


def test_b58encode_pads_only_leading_zeros():
    # Interior zero bytes must not become '1' characters.
    assert b58encode(b"\x00\x01\x00\x02") == "1" + b58encode(b"\x01\x00\x02")
    h160 = bytes.fromhex("20d6ce872fa96f9c6758145009b7812200591f95")
    addr = b58check(0x00, h160)
    assert addr == "13zdxB3mT2wkAW5BvoZpAvqv3aUNgD6LHb"
    assert not addr.startswith("11")


def test_milksad_raw_addresses_are_well_formed():
    for seed in range(64):
        addr = raw_entropy_p2pkh(libbitcoin_v36_entropy(seed))
        assert 26 <= len(addr) <= 34
        assert addr.startswith("1")


def test_pure_mt_matches_libbitcoin_entropy():
    for seed in (0, 1, 42, 0xDEADBEEF):
        assert mt19937_bytes_pure(seed, 32) == libbitcoin_v36_entropy(seed)


def test_derive_seed_rows_covers_types():
    rows = derive_seed_rows(0, {"milksad", "raw", "cluster", "php"}, 1, 0)
    types = {r[2] for r in rows}
    assert "milksad_bip44_p2pkh" in types
    assert "milksad_raw_p2pkh" in types
    assert any(t.startswith("cluster_off") for t in types)
    assert "phpcoinaddress_p2pkh" in types
    assert all(r[0] == 0 for r in rows)


def test_cluster_candidates_offsets():
    c = cluster_candidates(0)
    assert len(c) == 10
    assert c[0][0] == 0
    assert c[0][1].startswith("3")


def test_receive_count_expands():
    addrs = milksad_addresses(1, receive_count=3)
    assert "bip44_p2pkh" in addrs
    assert "bip44_c0_1" in addrs
    assert "bip44_c0_2" in addrs
