"""Tests for the BIP39 first-letter + index cipher decoder."""

import pytest

from research.chain.crack_time_will_tell_seed import bip39_check, load_wordlist
from research.chain.decode_letter_index_mnemonic import (
    DEFAULT_CIPHER,
    candidate_phrases,
    checksum_last_words,
    letter_group,
    mask_tiers,
    parse_cipher,
    phrases_from_cipher,
    readings,
    render_markdown,
    sweep_candidates,
)

PAIRS = [
    ("a", 6),
    ("m", 5),
    ("s", 5),
    ("p", 6),
    ("w", 4),
    ("l", 5),
    ("r", 5),
    ("a", 5),
    ("w", 7),
    ("b", 3),
    ("g", 3),
    ("w", 6),
]

BASE0 = "absorb mail salad panda wall lake radio absent warfare badge gallery want"
BASE1 = "absent maid sail palm walk lady radar above want bacon galaxy walnut"


@pytest.fixture(scope="module")
def wordlist():
    return load_wordlist()


def test_parse_cipher_accepts_compact_and_pair_syntax():
    assert parse_cipher(DEFAULT_CIPHER) == PAIRS
    assert parse_cipher("[('a', 6), ('m', 5)]") == PAIRS[:2]
    assert parse_cipher("A:6 m=5") == PAIRS[:2]


def test_parse_cipher_rejects_empty():
    with pytest.raises(ValueError):
        parse_cipher("no digits here")


def test_letter_group_is_contiguous_slice(wordlist):
    group = letter_group("a", wordlist)
    assert group[0] == "abandon"
    assert all(w.startswith("a") for w in group)
    assert wordlist[: len(group)] == group


def test_readings_cover_both_index_bases(wordlist):
    assert readings(("a", 6), wordlist, (0, 1)) == ["absorb", "absent"]
    assert readings(("w", 7), wordlist, (0,)) == ["warfare"]
    assert readings(("w", 7), wordlist, (1,)) == ["want"]


def test_readings_out_of_range_is_empty(wordlist):
    assert readings(("z", 999), wordlist, (0, 1)) == []


def test_phrases_from_cipher_single_base_matches_manual_decode(wordlist):
    (tag0, words0), = phrases_from_cipher(PAIRS, wordlist, (0,))
    (tag1, words1), = phrases_from_cipher(PAIRS, wordlist, (1,))
    assert (tag0, " ".join(words0)) == ("base0", BASE0)
    assert (tag1, " ".join(words1)) == ("base1", BASE1)


def test_neither_plain_base_reading_has_a_valid_checksum(wordlist):
    assert not bip39_check(BASE0.split(), wordlist)
    assert not bip39_check(BASE1.split(), wordlist)


def test_mixed_bases_span_full_product(wordlist):
    variants = phrases_from_cipher(PAIRS, wordlist, (0, 1))
    assert len(variants) == 2 ** len(PAIRS)
    assert len({" ".join(w) for _, w in variants}) == len(variants)


def test_checksum_last_words_yields_128_valid_completions(wordlist):
    prefix = BASE0.split()[:11]
    words = checksum_last_words(prefix, wordlist)
    assert len(words) == 128
    assert len(set(words)) == 128
    assert all(bip39_check([*prefix, w], wordlist) for w in words)
    # The cipher's own final word "want" fails; "absorb" is one of the 128.
    assert "absorb" in words
    assert "want" not in words


def test_checksum_last_words_rejects_bad_prefix_length(wordlist):
    with pytest.raises(ValueError):
        checksum_last_words(BASE0.split()[:5], wordlist)


def test_candidate_phrases_are_all_checksum_valid(wordlist):
    cands = candidate_phrases(PAIRS, wordlist)
    assert cands
    assert all(bip39_check(c["mnemonic"].split(), wordlist) for c in cands)
    assert all(c["origin"] == "cipher" for c in cands)
    assert len({c["mnemonic"] for c in cands}) == len(cands)


def test_repair_last_keeps_cipher_letter_by_default(wordlist):
    cands = candidate_phrases(PAIRS, wordlist, bases=(0,), repair_last=True)
    repaired = [c for c in cands if c["origin"] == "repair_last"]
    assert repaired
    assert all(c["mnemonic"].split()[-1].startswith("w") for c in repaired)
    assert all(bip39_check(c["mnemonic"].split(), wordlist) for c in repaired)


def test_repair_last_any_letter_includes_absorb_ending(wordlist):
    cands = candidate_phrases(
        PAIRS, wordlist, bases=(0,), repair_last=True, keep_last_letter=False
    )
    phrases = {c["mnemonic"] for c in cands}
    assert " ".join(BASE0.split()[:11] + ["absorb"]) in phrases
    assert len(phrases) == 128


def test_sweep_candidates_reports_no_hits_for_cipher_readings(wordlist):
    cands = candidate_phrases(PAIRS, wordlist, bases=(0,), repair_last=True)[:3]
    hits, stats = sweep_candidates(cands, [""], ["m/44'/0'/0'/0/0"], workers=1, verbose=False)
    assert hits == []
    assert stats["seeds_swept"] == len(cands)
    assert min(stats["mask_tiers"]) >= 40


def test_mask_tiers_floor_keeps_135_and_drops_narrow_tiers():
    tiers = mask_tiers(40)
    assert 135 in tiers
    assert all(n >= 40 for n in tiers)
    assert mask_tiers(1).keys() > tiers.keys()


def test_render_markdown_reports_counts_and_no_hit_verdict(wordlist):
    cands = candidate_phrases(PAIRS, wordlist)
    report = {
        "cipher": DEFAULT_CIPHER,
        "bases": [0, 1],
        "pairs": [[letter, num] for letter, num in PAIRS],
        "readings": {f"{letter}{num}": readings((letter, num), wordlist, (0, 1)) for letter, num in PAIRS},
        "stats": {"candidates": len(cands), "seeds_swept": len(cands), "elapsed_s": 1.0, "mask_tiers": [40, 135]},
        "candidates": cands,
        "hits": [],
        "passphrases": [""],
        "paths": ["m/44'/0'/0'/0/0"],
        "targets": {"p135": "x"},
    }
    md = render_markdown(report, wordlist)
    assert "| `a6` | absorb | absent |" in md
    assert f"checksum-valid: {len(cands)}" in md
    assert "**Hits: 0**" in md
