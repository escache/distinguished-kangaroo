from __future__ import annotations

import csv
from pathlib import Path

from research.puzzles.entropy_prefix_test import (
    KnownKey,
    Model,
    _candidate,
    load_contiguous_prefix,
    model_catalog,
    score_seed,
    seed_shell,
    sweep,
)


def test_entropy_shells_are_disjoint_and_cover_the_bounded_seed_space():
    observed = [seed for bits in range(6) for seed in seed_shell(bits)]
    assert observed == list(range(32))


def test_every_builtin_model_respects_each_puzzle_range():
    for model in model_catalog():
        generated = model.generate(0x2A, 6)
        for index in range(1, 80):
            key = next(generated)
            assert 1 << (index - 1) <= key < 1 << index


def test_masked_high_bits_do_not_affect_the_visible_candidate():
    index = 20
    visible = 0x34567
    assert _candidate(index, visible) == _candidate(index, visible | (0xDEADBEEF << 100))


def test_strict_walk_forward_recovers_a_synthetic_seed():
    def generator(seed: int, _bits: int):
        index = 1
        state = seed
        while True:
            state = 5 * state + 3
            yield _candidate(index, state)
            index += 1

    model = Model("synthetic", "test generator", generator)
    stream = generator(11, 4)
    keys = [KnownKey(index, next(stream)) for index in range(1, 13)]

    results = sweep(keys, [model], max_entropy_bits=4)
    best = max(results, key=lambda row: row.matches)

    assert (best.seed, best.entropy_bits, best.matches, best.first_failure) == (11, 4, 12, None)


def test_a_mismatch_ends_the_score_even_if_a_later_value_matches():
    values = [1, 3, 7]
    model = Model("fixed", "fixed values", lambda _seed, _bits: iter(values))
    keys = [KnownKey(1, 1), KnownKey(2, 2), KnownKey(3, 7)]

    result = score_seed(model, 0, 0, keys)

    assert result.matches == 1
    assert result.first_failure == 2


def test_loader_stops_at_first_unsolved_row(tmp_path: Path):
    path = tmp_path / "keys.csv"
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["bits", "private_key"])
        writer.writeheader()
        writer.writerows([
            {"bits": "1", "private_key": "1"},
            {"bits": "2", "private_key": "3"},
            {"bits": "3", "private_key": ""},
            {"bits": "4", "private_key": "f"},
        ])

    assert load_contiguous_prefix(path) == [KnownKey(1, 1), KnownKey(2, 3)]
