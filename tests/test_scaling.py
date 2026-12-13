"""Tests for post-slot scaling analysis and external schema validation."""

from __future__ import annotations

import json
import math
from pathlib import Path

import pytest

from kangaroo_solver.ctheory import d1_kangaroo_required_ops, decompose_full
from kangaroo_solver.external_schema import (
    load_external_dataset,
    validate_external_dataset,
    validate_external_slot,
)
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles
from kangaroo_solver.slot_scaling import (
    ASYMPTOTIC_OFFSET,
    FLOOR_OPS,
    FLOOR_OPS_BITS,
    actual_min_search_ops_bits,
    asymptotic_min_bits,
    asymptotic_min_bits_from_r1,
    check_floor_for_small_n,
    external_entry_from_key,
    is_on_ops_floor,
)

FIXTURE = Path(__file__).parent / "fixtures" / "external_slot_sample.json"


def test_floor_ops_bits_constant():
    assert math.isclose(FLOOR_OPS_BITS, math.log2(2_000_000), rel_tol=0, abs_tol=1e-9)


def test_small_n_on_two_million_floor():
    for p in load_puzzles():
        if not p.private_key or p.number > 56:
            continue
        d = decompose_full(int(p.private_key, 16))
        assert d1_kangaroo_required_ops(d.r1) == FLOOR_OPS
        assert is_on_ops_floor(d.r1)
        assert check_floor_for_small_n(p.number, d.r1)
        assert math.isclose(
            actual_min_search_ops_bits(d.r1),
            FLOOR_OPS_BITS,
            rel_tol=0,
            abs_tol=1e-9,
        )


def test_large_n_asymptotic_matches_required_ops():
    for n in (70, 100, 135):
        p = get_puzzle(n)
        assert p and p.private_key
        d = decompose_full(int(p.private_key, 16))
        actual = actual_min_search_ops_bits(d.r1)
        estimate = asymptotic_min_bits_from_r1(n, d.r1)
        assert math.isclose(actual, estimate, abs_tol=1e-9)
        assert actual > FLOOR_OPS_BITS


def test_asymptotic_n_over_three_large_n():
    p = get_puzzle(135)
    assert p and p.private_key
    d = decompose_full(int(p.private_key, 16))
    rough = asymptotic_min_bits(135)
    assert math.isclose(rough, 135 / 3 + ASYMPTOTIC_OFFSET, abs_tol=0.5)
    assert math.isclose(actual_min_search_ops_bits(d.r1), rough, abs_tol=0.5)


def test_external_fixture_validates():
    results = validate_external_dataset(FIXTURE)
    assert len(results) == 3
    assert all(r.ok for r in results)


def test_validate_external_slot_rejects_bad_slot():
    entry = external_entry_from_key(70, int(get_puzzle(70).private_key, 16))
    entry["instant_oracle_slot"]["r1"] += 1
    assert not validate_external_slot(entry)


def test_external_entry_builder_roundtrip():
    p = get_puzzle(70)
    assert p and p.private_key
    k = int(p.private_key, 16)
    entry = external_entry_from_key(70, k)
    assert validate_external_slot(entry)


def test_load_external_dataset_list_and_wrapped():
    wrapped = {"entries": json.loads(FIXTURE.read_text())}
    assert len(load_external_dataset(FIXTURE)) == 3
    tmp = Path(__file__).parent / "_tmp_wrapped.json"
    tmp.write_text(json.dumps(wrapped))
    try:
        assert len(load_external_dataset(tmp)) == 3
    finally:
        tmp.unlink(missing_ok=True)


def test_min_bits_integer_tolerance():
    p = get_puzzle(70)
    assert p and p.private_key
    entry = external_entry_from_key(70, int(p.private_key, 16))
    entry["min_search_ops_bits_if_slot_known"] = 26
    assert validate_external_slot(entry)
    entry["min_search_ops_bits_if_slot_known"] = 30
    assert not validate_external_slot(entry)
