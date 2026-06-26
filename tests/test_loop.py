from shor_sim.empirical import run_empirical_subprocess, success_rate
from shor_sim.loop import self_improving_shor


def test_empirical_subprocess_serial():
    records = run_empirical_subprocess([15, 21], trials=10, seed=1)
    assert len(records) == 20
    assert success_rate(records) > 0.0


def test_empirical_subprocess_parallel_matches_count():
    records = run_empirical_subprocess(
        [15, 35], trials=4, parallel=True, max_workers=2, seed=2
    )
    assert len(records) == 8


def test_empirical_requires_positive_trials():
    import pytest

    with pytest.raises(ValueError):
        run_empirical_subprocess([15], trials=0)


def test_self_improving_loop_runs_and_scales_bits():
    history, params = self_improving_shor(
        initial_bit_length=8,
        max_gens=6,
        max_bit=12,
        empirical_passes=3,
        suite_window=2,
        seed=0,
    )
    assert len(history) == 6
    bits = [r.bit_length for r in history]
    # Monotonic non-decreasing, capped at max_bit.
    assert bits == sorted(bits)
    assert max(bits) <= 12
    assert bits[0] == 9  # ramps +1 on the first generation
    # Parameters and quantum estimates are populated each generation.
    for r in history:
        assert r.trials >= 1
        assert r.quantum.logical_qubits >= 2 * r.bit_length
        # The empirical batch used the pre-improvement trial count.
        assert r.analysis.n_records == r.improvement.old_trials * len(r.test_suite)
    assert params.trials >= 1


def test_self_improving_loop_reproducible():
    h1, p1 = self_improving_shor(initial_bit_length=8, max_gens=4, max_bit=10, seed=42)
    h2, p2 = self_improving_shor(initial_bit_length=8, max_gens=4, max_bit=10, seed=42)
    assert [r.primary_n for r in h1] == [r.primary_n for r in h2]
    assert p1.trials == p2.trials
