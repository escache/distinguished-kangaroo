import pytest

from shor_sim.wolfram_mix import advance


def test_identity_rule_key_injection():
    # Rule 204 copies the center cell unchanged.
    assert advance(0b1010, 0b0110, 204, "plain", 4) == 0b1010
    assert advance(0b1010, 0b0110, 204, "xor", 4) == 0b1100
    assert advance(0b1010, 0b0110, 204, "add", 4) == 0
    assert advance(0b1010, 0b0110, 204, "rotate_xor", 4) == 0b0011


def test_xor_returns_are_structural():
    key = 123456
    assert advance(advance(key, key, 204, "xor"), key, 204, "xor") == key
    assert advance(key, key, 0, "xor") == key


def test_unknown_operation():
    with pytest.raises(ValueError):
        advance(1, 1, 30, "missing")
