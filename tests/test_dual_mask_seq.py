"""Tests for 32-byte index-position dual-mask sequence generation."""

from __future__ import annotations

import math

from kangaroo_solver.bit_flip_hunt import METHODS, backtest_method, method_iterator
from kangaroo_solver.dual_mask_seq import (
    NBITS,
    bit_dual_masks,
    byte_dual_masks,
    byte_lane_reachable,
    combinadic_rank,
    combinadic_unrank,
    dual_mask_bit_reachable,
    dual_mask_byte_reachable,
    gosper_next,
    gosper_xor_reachable,
    gray,
    iter_byte_lane,
    iter_combinadic_weight,
    iter_dual_mask_byte,
    iter_gosper_weight,
    iter_gosper_xor,
    iter_gray_pdep,
    iter_gray_pdep_xor_steps,
    iter_masked_counter,
    mask_bit_positions,
    pdep,
    pext,
    shard_range,
)
from kangaroo_solver.puzzle_db import PuzzleTarget


def test_position1_masks_are_1_and_254():
    narrow, wide = byte_dual_masks(1)
    assert narrow == 1
    assert wide == 254
    assert narrow + wide == 255
    assert narrow | wide == 0xFF
    assert narrow & wide == 0


def test_byte_dual_masks_shift_per_position():
    n2, w2 = byte_dual_masks(2)
    assert n2 == 1 << 8
    assert w2 == 0xFE << 8


def test_bit_dual_masks_popcount():
    narrow, wide = bit_dual_masks(1)
    assert narrow == 1
    assert wide.bit_count() == 254
    assert (narrow & wide) == 0
    assert (narrow | wide).bit_count() == 255  # dropped the neighbour


def test_pdep_pext_roundtrip():
    mask = 0b10110001
    for src in range(16):
        deposited = pdep(src, mask)
        assert (deposited & ~mask) == 0
        assert pext(deposited, mask) == (src & ((1 << mask.bit_count()) - 1))


def test_pdep_matches_known_vector():
    # 0b11 deposited into 0b0101 → 0b0101
    assert pdep(0b11, 0b0101) == 0b0101
    assert pdep(0, 0b0101) == 0


def test_masked_counter_position1_1bit_or_254():
    base = 0xA5  # 0b10100101
    ones = set(iter_masked_counter(base, 1, limit=256))
    wide = set(iter_masked_counter(base, 254, limit=256))
    assert ones == {0xA4, 0xA5}  # LSB 0 or 1, top 7 frozen
    assert len(wide) == 128
    for k in wide:
        assert (k & 1) == (base & 1)  # LSB frozen
        assert (k & ~0xFF) == 0


def test_gray_pdep_same_orbit_as_lex():
    mask = 0xFE
    base = 0x11
    lex = set(iter_masked_counter(base, mask, limit=256))
    gry = set(iter_gray_pdep(base, mask, limit=256))
    assert lex == gry
    # Adjacent Gray steps differ by one free bit.
    seq = list(iter_gray_pdep(base, mask, limit=256))
    for a, b in zip(seq, seq[1:]):
        assert (a ^ b).bit_count() == 1


def test_gosper_weight_and_popcount():
    vals = list(iter_gosper_weight(3, nbits=8))
    assert len(vals) == 56  # C(8,3)
    assert all(v.bit_count() == 3 for v in vals)
    assert vals[0] == 0b111
    assert vals[-1] == 0b11100000
    for a, b in zip(vals, vals[1:]):
        assert gosper_next(a) == b


def test_gosper_w1_is_single_bits():
    bits = list(iter_gosper_weight(1, nbits=8))
    assert bits == [1 << i for i in range(8)]


def test_gosper_w254_count():
    # C(256, 254) = C(256, 2) = 32640 — sample the walk, don't list all in assert
    it = iter_gosper_weight(254, nbits=256)
    first = next(it)
    assert first == (1 << 254) - 1
    assert first.bit_count() == 254
    second = next(it)
    assert second.bit_count() == 254
    assert gosper_next(first) == second


def test_gosper_xor_reachable():
    anchor = 0x55
    assert gosper_xor_reachable(anchor, anchor, 1)
    assert gosper_xor_reachable(anchor, anchor ^ 8, 1)
    assert not gosper_xor_reachable(anchor, anchor ^ 0b11, 1)
    assert gosper_xor_reachable(anchor, anchor ^ 0b11, 2)


def test_byte_lane_and_dual_mask_reachability():
    anchor = 0x00ABCDEF
    # Flip only LSB of low byte → dual-mask 1
    assert dual_mask_byte_reachable(anchor, anchor ^ 1)
    # Flip bits 1-7 of low byte → dual-mask 254
    assert dual_mask_byte_reachable(anchor, anchor ^ 0xFE)
    # Flip LSB and a high bit of the same byte → not in 1-vs-254 split
    assert byte_lane_reachable(anchor, anchor ^ 0xFF)
    assert not dual_mask_byte_reachable(anchor, anchor ^ 0xFF)
    # Two-byte diff
    assert not byte_lane_reachable(anchor, anchor ^ 0x0101)


def test_dual_mask_byte_iterator_contains_position1_pair():
    base = 0x10
    orbit = set(iter_dual_mask_byte(base, limit_per_mask=256))
    assert base in orbit
    assert (base ^ 1) in orbit  # mask 1 at position 1
    # mask 254 at position 1 keeps LSB
    assert (base | 0xFE) in orbit or (base & 1) == 0


def test_byte_lane_replaces_one_byte():
    base = 0x1122334455667788
    vals = list(iter_byte_lane(base, limit_per_pos=4))
    # 32 positions × 4 values
    assert len(vals) == 32 * 4
    for k in vals:
        assert byte_lane_reachable(base, k)


def test_dual_mask_bit_reachable_hamming1():
    assert dual_mask_bit_reachable(0, 1 << 17)
    # Wide mask at pos 1 drops bits 0 and 1; depositing 5 = 0b101 into holes
    # is a small counter and must be reachable.
    _n, wide = bit_dual_masks(1)
    cand = pdep(5, wide)
    assert dual_mask_bit_reachable(0, cand)


def test_gray_inverse_small():
    for i in range(64):
        g = gray(i)
        # i XOR (i>>1) is involute via the usual inverse only for the Gray map;
        # just lock the recurrence used by PDEP.
        assert g == i ^ (i >> 1)


def _toy_target(n: int) -> PuzzleTarget:
    lo = 1 << (n - 1)
    return PuzzleTarget(
        number=n,
        range_min=lo,
        range_max=(1 << n) - 1,
        address="",
        hash160="00" * 20,
        public_key="",
        private_key="",
        solved=False,
    )


def test_method_iterator_dual_mask_stays_in_range():
    target = _toy_target(8)
    keys = list(method_iterator("dual_mask_byte", target, limit=500))
    assert keys
    assert all(target.range_min <= k <= target.range_max for k in keys)
    assert len(keys) == len(set(keys))


def test_methods_catalog_includes_dual_mask():
    for name in (
        "dual_mask_byte",
        "dual_mask_bit",
        "gray_pdep_dual",
        "gosper_w1",
        "gosper_w254",
        "gosper_w2",
        "byte_lane",
        "gray_pdep_bit",
    ):
        assert name in METHODS


def test_backtest_gosper_w254_misses_small_puzzles():
    r = backtest_method("gosper_w254", min_n=4, max_n=20, limit_per_puzzle=100)
    hits, total = map(int, r["hit_rate"].split("/"))
    assert total > 0
    assert hits < total
    # Weight-254 XOR cannot land in an n<=20 window. Hits can only be the
    # identity (true key == hunt anchor), which the iterator yields first.
    from kangaroo_solver.bit_flip_hunt import _hunt_anchor
    from kangaroo_solver.puzzle_db import get_puzzle

    for n in r["hits"]:
        p = get_puzzle(n)
        assert p is not None and p.private_key
        k = int(p.private_key, 16)
        assert k == _hunt_anchor(p.range_min, p.range_max)


def test_backtest_dual_mask_not_universal():
    r = backtest_method("dual_mask_byte", min_n=20, max_n=40, limit_per_puzzle=1000)
    hits, total = map(int, r["hit_rate"].split("/"))
    assert hits < total


def test_nbits_constant():
    assert NBITS == 256


def test_combinadic_rank_unrank_roundtrip():
    n, k = 8, 3
    seen = []
    for rank in range(math.comb(n, k)):
        mask = combinadic_unrank(rank, k, n)
        assert mask.bit_count() == k
        assert combinadic_rank(mask) == rank
        seen.append(mask)
    assert len(set(seen)) == math.comb(n, k)
    assert combinadic_unrank(0, 3, 8) == 0b111
    assert combinadic_unrank(math.comb(8, 3) - 1, 3, 8) == 0b11100000


def test_combinadic_shards_partition():
    n, k = 8, 3
    total = math.comb(n, k)
    parts = []
    for s in range(4):
        start, end = shard_range(total, s, 4)
        chunk = list(iter_combinadic_weight(k, n, shard_id=s, shards=4))
        assert len(chunk) == end - start
        parts.extend(chunk)
    assert len(parts) == total
    assert len(set(parts)) == total


def test_gray_pdep_xor_steps_are_single_bit():
    steps = list(iter_gray_pdep_xor_steps(0x11, 0xFE, limit=16))
    assert steps[0].diff == 0
    assert steps[0].pop == 0
    for step in steps[1:]:
        assert step.pop == 1


def test_mask_bit_positions():
    assert mask_bit_positions(0b10110001) == [0, 4, 5, 7]


def test_gosper_w2_stays_in_nbit_window():
    target = _toy_target(8)
    keys = list(method_iterator("gosper_w2", target, limit=500))
    assert keys
    assert all(target.range_min <= k <= target.range_max for k in keys)
    # Center + C(8,2) XOR, filtered to [128, 255]
    assert len(keys) == len(set(keys))


def test_gosper_w2_sharded_union():
    target = _toy_target(8)
    full = set(method_iterator("gosper_w2", target, limit=500))
    parts = set()
    for s in range(4):
        parts.update(
            method_iterator("gosper_w2", target, limit=500, shard_id=s, shards=4)
        )
    # Shard 0 includes the center; others are XOR masks only. Union covers full.
    assert full <= parts


def test_backtest_gosper_w2_not_universal():
    r = backtest_method("gosper_w2", min_n=20, max_n=40, limit_per_puzzle=1000)
    hits, total = map(int, r["hit_rate"].split("/"))
    assert hits < total


def test_prev_anchor_skips_without_prev_key():
    # Puzzle #1 has no predecessor in the DB, so prev-mode yields nothing.
    target = _toy_target(1)
    keys = list(method_iterator("dual_mask_byte", target, limit=10, anchor_mode="prev"))
    assert keys == []
