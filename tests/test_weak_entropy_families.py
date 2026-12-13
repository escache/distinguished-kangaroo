"""Weak-entropy PRNG families checked against real runtime output.

Every vector below was produced by running the vulnerable runtime itself:

    OpenJDK 17   new Random(seed).nextBytes(), SHA1PRNG setSeed()
    glibc 2.35   srandom(seed); random()
    libstdc++11  std::minstd_rand0 / std::minstd_rand
    PHP 8.1      mt_rand() in MT_RAND_MT19937 and MT_RAND_PHP (pre-7.1) modes
    Mono 6       new Random(seed).NextBytes() (.NET compat algorithm)
    node 20 (V8) Math.random()
"""

import json
from pathlib import Path

import pytest

from scan_weak_entropy_families import address_for, candidate_privkey, key_hash160s
from weak_entropy_families import (
    FAMILIES,
    MT_RAND_PHP,
    DotNetRandom,
    GlibcRandom,
    JavaRandom,
    Lehmer,
    PhpMtRand,
    dotnet_random_bytes,
    family_keystream,
    java_random_bytes,
    java_sha1prng_bytes,
    phpcoinaddress_privkey_php,
    v8_math_random_sequence,
    v8_recover_state,
    v8_to_double,
    v8_xorshift128,
)

V8_FIXTURE = Path(__file__).parent / "fixtures" / "v8_math_random.json"


def test_java_util_random_next_bytes():
    assert java_random_bytes(0, 32).hex() == (
        "60b420bb3851d9d47acb933dbe70399bf6c92da33af01d4fb770e98c0325f41d"
    )
    assert java_random_bytes(42, 32).hex() == (
        "359d41baf78afe0de1bbe7ae28c0450ce43c084f4bbb2bf1839dee466d852cb5"
    )
    assert java_random_bytes(1234567890123, 32).hex() == (
        "d4e77aff140a1b8a34d267c4fe0fd0d3d0105bc9d39f79b9725e8ec27288d3f4"
    )


def test_java_util_random_scalars():
    assert JavaRandom(0).next_int() == -1155484576
    assert JavaRandom(0).next_long() == -4962768465676381896


def test_java_sha1prng_matches_sun_provider():
    # SecureRandom.getInstance("SHA1PRNG", "SUN"); setSeed(...)
    assert java_sha1prng_bytes(42).hex() == (
        "d50ac288b90ede2e311b02376bca7c702fb62a27ba1a100ecb1e7ec5d79bbdbd"
    )
    assert java_sha1prng_bytes(1690000000000).hex() == (
        "87a424dd285248134e8e22e1237283fc4bb35f8e11353017e0d4f77d87d414c8"
    )
    assert java_sha1prng_bytes(b"hunter2").hex() == (
        "58815970be77b3720276f63db198b1fa42e5cc0285cd23972d7f7ac11d3380c5"
    )


def test_java_sha1prng_stream_is_continuous():
    # two nextBytes(32) calls equal one nextBytes(64): the 20-byte digest
    # remainder carries over between calls
    assert java_sha1prng_bytes(42, 64)[32:].hex() == (
        "038e19c067787310b2f7e00c11e1dbe57eaf77b1212cf30e4fef9470f96fa6a2"
    )


@pytest.mark.parametrize(
    "seed,expected",
    [
        (1, [1804289383, 846930886, 1681692777, 1714636915]),
        (42, [71876166, 708592740, 1483128881, 907283241]),
        (1690000000, [30851184, 150943159, 548128284, 979058127]),
    ],
)
def test_glibc_random(seed, expected):
    rng = GlibcRandom(seed)
    assert [rng.next() for _ in range(4)] == expected


def test_glibc_maps_seed_zero_to_one():
    assert GlibcRandom(0).next() == GlibcRandom(1).next()


def test_minstd_generators():
    rng0 = Lehmer(42, 16807)
    assert [rng0.next() for _ in range(3)] == [705894, 1126542223, 1579310009]
    rng1 = Lehmer(1690000000, 48271)
    assert [rng1.next() for _ in range(3)] == [1528701411, 112732167, 2118355406]


@pytest.mark.parametrize(
    "seed,modern,legacy",
    [
        (0, [1178568022, 1273124119, 1535857466], [963932192, 1273124119, 1535857466]),
        (42, [804318771, 1710563033, 2041643438], [1354439493, 1710563033, 2041643438]),
        (
            1690000000,
            [1857221703, 1950114612, 605604674],
            [1857221703, 192386626, 1532182068],
        ),
    ],
)
def test_php_mt_rand_both_twists(seed, modern, legacy):
    rng = PhpMtRand(seed)
    assert [rng.rand() for _ in range(3)] == modern
    rng = PhpMtRand(seed, MT_RAND_PHP)
    assert [rng.rand() for _ in range(3)] == legacy


def test_phpcoinaddress_key_loop():
    assert phpcoinaddress_privkey_php(0, "mt19937").hex() == (
        "c22f75c043fbc36709d315f2245746d8588c3ac1e62757ae5851a5194d480994"
    )
    assert phpcoinaddress_privkey_php(0, MT_RAND_PHP).hex() == (
        "7297b7269adb8bd86c9f5b9c8e4c1a0e08bb9c7acacf8784916412d6ec56e85b"
    )
    assert phpcoinaddress_privkey_php(1690000000, MT_RAND_PHP).hex() == (
        "dc16b686ec1068fa406b34596ef6459eff9c1a24b1c1fd5a8c28d935358ac364"
    )


def test_phpcoinaddress_twists_differ():
    modern = phpcoinaddress_privkey_php(42, "mt19937")
    legacy = phpcoinaddress_privkey_php(42, MT_RAND_PHP)
    assert modern != legacy


def test_dotnet_system_random():
    assert dotnet_random_bytes(42).hex() == (
        "3e17ba96ae04cd3b99869e56f0adbf3a6fb74d2555175dcc6e8b0914579ab036"
    )
    # negative mj / int32 overflow path
    assert dotnet_random_bytes(1690000000).hex() == (
        "f7e4b4c831f0af49b5c685098946618244cb0dd86183a92044b6772caec12226"
    )
    rng = DotNetRandom(1)
    assert [rng.internal_sample() for _ in range(2)] == [534011718, 237820880]


def test_v8_round_trip():
    state0, state1 = 0x0123456789ABCDEF, 0xFEDCBA9876543210
    values = v8_math_random_sequence(state0, state1, 64)
    assert all(0.0 <= v < 1.0 for v in values)
    # the visible order is the generation order reversed inside each 64 block
    s0, s1 = state0, state1
    s0, s1 = v8_xorshift128(s0, s1)
    assert values[63] == v8_to_double(s0)


def test_v8_state_recovery_predicts_node_output():
    observed = json.loads(V8_FIXTURE.read_text())
    state0, state1 = v8_recover_state(observed[:64])
    predicted = v8_math_random_sequence(state0, state1, len(observed) - 64)
    assert predicted == observed[64:]


def test_v8_recovery_needs_a_full_block():
    observed = json.loads(V8_FIXTURE.read_text())
    with pytest.raises(ValueError):
        v8_recover_state(observed[:10])


def test_every_family_produces_a_valid_key():
    for family_id in FAMILIES:
        assert len(family_keystream(family_id, 12345, 32)) == 32
        assert candidate_privkey(family_id, 12345) is not None


def test_family_addresses_are_well_formed():
    priv = candidate_privkey("java_util_random", 1700000000123)
    forms = key_hash160s(priv)
    assert address_for("p2pkh", forms["p2pkh"]).startswith("1")
    assert address_for("p2sh_p2wpkh", forms["p2sh_p2wpkh"]).startswith("3")
    assert address_for("p2wpkh", forms["p2wpkh"]).startswith("bc1q")


def test_registry_metadata_is_complete():
    for family in FAMILIES.values():
        assert family.name and family.ecosystem and family.reference
        assert 20 <= family.seed_bits <= 64
