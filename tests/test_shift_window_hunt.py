"""Tests for hunt_shift_windows helpers."""

from __future__ import annotations

from hunt_shift_windows import hamming_ball


def test_hamming_ball_weight1():
    vals = list(hamming_ball(0b1010, 4, 1, 100))
    assert 0b1010 in vals
    assert len(vals) == 1 + 4  # center + 4 single flips


def test_hamming_ball_respects_limit():
    vals = list(hamming_ball(0, 8, 8, 5))
    assert len(vals) == 5
