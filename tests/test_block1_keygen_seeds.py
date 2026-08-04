"""Tests for the 2009 key-generation seed sweep."""

from __future__ import annotations

import json

import research.scans.scan_block1_keygen_seeds as sweep_mod
from kangaroo_solver import block1
from kangaroo_solver.secp256k1 import N, scalar_mul


def test_planted_key_is_recovered():
    hypothesis = sweep_mod.build_hypotheses(["glibc_rand"])[0]
    seed = sweep_mod.BLOCK1_TIMESTAMP - 4
    key = sweep_mod.candidate_key(hypothesis, seed)
    assert key is not None
    point = scalar_mul(key)

    report = sweep_mod.sweep([hypothesis], {point[0]: "planted"}, sweep_mod.BLOCK1_TIMESTAMP, 10, 1, verbose=False)

    assert [(h.seed, h.target) for h in report.hits] == [(seed, "planted")]
    assert report.candidates_tested == 21


def test_unrelated_target_is_not_matched():
    hypotheses = sweep_mod.build_hypotheses()
    point = scalar_mul(0xC0FFEE)

    report = sweep_mod.sweep(hypotheses, {point[0]: "unrelated"}, sweep_mod.BLOCK1_TIMESTAMP, 5, 1, verbose=False)

    assert not report.hits
    assert report.candidates_tested > 100


def test_hypotheses_cover_distinct_keys_apart_from_known_aliases():
    # minstd_rand0/avr_libc_rand share a Lehmer stream, and the PHP < 7.1 byte fill
    # only diverges from PHPCoinAddress when the first draw hits 0xff.
    aliases = {"avr_libc_rand", "phpcoinaddress_legacy"}
    keys = {}
    for hypothesis in sweep_mod.build_hypotheses():
        seed = next(sweep_mod.seed_values(hypothesis, sweep_mod.BLOCK1_TIMESTAMP, 0, 1))
        value = sweep_mod.candidate_key(hypothesis, seed)
        assert value is None or 0 < value < N
        if hypothesis.id not in aliases and value is not None:
            keys[hypothesis.id] = value
    assert len(set(keys.values())) == len(keys)


def test_millisecond_families_get_millisecond_seeds():
    java = next(h for h in sweep_mod.build_hypotheses() if h.id == "java_util_random")
    assert java.unit == "ms"
    first = next(sweep_mod.seed_values(java, sweep_mod.BLOCK1_TIMESTAMP, 2, 1))
    assert first == (sweep_mod.BLOCK1_TIMESTAMP - 2) * 1000


def test_unanchored_families_excluded_by_default():
    default_ids = {h.id for h in sweep_mod.build_hypotheses()}
    assert not (default_ids & sweep_mod.UNANCHORED_FAMILIES)
    opted_in = {h.id for h in sweep_mod.build_hypotheses(include_unanchored=True)}
    assert sweep_mod.UNANCHORED_FAMILIES <= opted_in


def test_block1_pubkey_is_a_target():
    targets = sweep_mod.load_targets()
    x = int(block1.PUBLIC_KEY_COMPRESSED[2:], 16)
    assert targets[x] == "block1_coinbase_R"
    assert len(targets) > 100


def test_report_documents_uncovered_entropy_path():
    report = sweep_mod.SweepReport(center=sweep_mod.BLOCK1_TIMESTAMP, window_seconds=1, stride_seconds=1, targets=2)
    payload = sweep_mod.build_payload(report)
    text = sweep_mod.render_markdown(payload, "output/x.json")

    assert "RAND_screen" in json.dumps(payload)
    assert "Not covered" in text
    assert "reproduces the block, not the wallet key" in text
