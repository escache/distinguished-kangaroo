import pytest

from kangaroo_solver.fast_ec import (
    native_available,
    native_herd,
    native_hit_key,
    scalar_mul,
)
from kangaroo_solver.kangaroo import _precompute_jumps, _x_key


pytestmark = pytest.mark.skipif(
    not native_available(),
    reason="native kangaroo extension is unavailable",
)


@pytest.mark.parametrize("use_negation", [False, True])
def test_native_hits_match_python_keys_before_each_step(use_negation):
    jumps, jump_points = _precompute_jumps()
    points = [scalar_mul(1 + index * 997) for index in range(32)]
    distances = [index * 997 for index in range(32)]
    herd = native_herd(
        points,
        distances,
        jumps,
        jump_points,
        0,
        0,
        use_negation,
    )

    for _ in range(32):
        expected = {
            _x_key(
                point[0] << 192 | point[1] << 128 | point[2] << 64 | point[3],
                use_negation,
            )
            for point in herd.points()
            if point is not None
        }
        actual = {
            native_hit_key(words)
            for words, _, _ in herd.step()
        }
        assert actual == expected
