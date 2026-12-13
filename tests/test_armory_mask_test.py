import hashlib

from research.puzzles.armory_mask_test import (
    armory_hmac256,
    chained_child,
    derive_chaincode,
    generated_keys,
    root_variants,
    sha256d,
    uncompressed_pubkey,
)


def test_armory_chain_matches_upstream_known_answer_vectors():
    # BitcoinArmory pytest/testPyBtcAddress.py at commit 2a6fc535:
    # root aa*32, chaincode ee*32 -> these first two children.
    root = int.from_bytes(bytes.fromhex("aa" * 32), "big")
    chaincode = bytes.fromhex("ee" * 32)
    child1 = chained_child(root, chaincode)
    child2 = chained_child(child1, chaincode)
    assert f"{child1:064x}" == "0db5c1e9a8d1ebc0525bdb534626033b948804a9a34871d67bf58a3df11d6888"
    assert f"{child2:064x}" == "5db1314a20ae9fc978477ab3fe16ab17b246d813a541ecdd4143fcf082b19407"


def test_armory_uses_uncompressed_public_keys():
    assert uncompressed_pubkey(1).hex() == (
        "0479be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798"
        "483ada7726a3c4655da4fbfc0e1108a8fd17b448a68554199c47d08ffb10d4b8"
    )


def test_chaincode_formula_is_explicit_armory_compatibility_hmac():
    root = 1
    key = sha256d(root.to_bytes(32, "big"))
    assert derive_chaincode(root) == armory_hmac256(key, b"Derive Chaincode from Root Key")
    # The historical 32-byte-pad construction intentionally differs from RFC HMAC.
    import hmac
    assert derive_chaincode(root) != hmac.new(key, b"Derive Chaincode from Root Key", hashlib.sha256).digest()


def test_first_output_conventions_are_distinct_and_consistent():
    root = 1
    rooted = generated_keys(root, 3, "root")
    child_zero = generated_keys(root, 2, "child-0")
    assert rooted[0] == root
    assert rooted[1:] == child_zero


def test_root_variants_are_valid_and_unique():
    variants = root_variants("bitcoin")
    values = [value for _, value in variants]
    assert values
    assert len(values) == len(set(values))
    assert all(value > 0 for value in values)
