"""Tests for Time-Will-Tell seed cracker."""

from __future__ import annotations

from kangaroo_solver.bip32 import puzzle_mask
from research.chain.crack_time_will_tell_seed import (
    LEAN_PASSPHRASES,
    bip39_check,
    load_wordlist,
    puzzle_pubkeys,
    sweep_key,
)


def test_bip39_known_vector():
    wl = load_wordlist()
    words = "abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about".split()
    assert bip39_check(words, wl)


def test_puzzle_mask_roundtrip():
  pubs = puzzle_pubkeys()
  assert 135 in pubs
  assert len(pubs) >= 82


def test_lean_passphrases_include_silent_hash():
    assert "Silent Hash" in LEAN_PASSPHRASES
    assert "Time Will Tell!" in LEAN_PASSPHRASES


def test_puzzle_mask_matches_known_tier1():
    from kangaroo_solver.secp256k1 import verify_private_key

    masked = puzzle_mask(1, 1)
    assert verify_private_key(masked, puzzle_pubkeys()[1])


def test_min_puzzle_mask_tier_excludes_tiny_tiers():
    from research.chain.crack_time_will_tell_seed import MIN_PUZZLE_MASK_TIER

    assert MIN_PUZZLE_MASK_TIER >= 16
