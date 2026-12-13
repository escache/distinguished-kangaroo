import pytest

from shor_sim.analysis import ewma
from shor_sim.empirical import run_empirical_subprocess, success_rate
from shor_sim.loop import (
    Parameters,
    adaptive_bit_step,
    default_candidate_methods,
    self_improving_shor,
)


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
    assert p1.order_method == p2.order_method


def test_parameters_carry_tunable_knobs():
    params = Parameters()
    assert params.trials == 30
    assert params.order_method == "auto"
    assert params.max_order_steps is None
    assert (params.parallel, params.max_workers, params.chunk_size) == (
        False,
        None,
        None,
    )


def test_adaptive_bit_step_slows_as_runtime_grows():
    def step(mean_time):
        return adaptive_bit_step(mean_time, threshold=0.1, max_step=4)

    assert step(0.0) == 4
    assert step(0.005) == 4  # 5% of threshold
    assert step(0.02) == 2  # 20%
    assert step(0.04) == 1  # 40%
    assert step(0.09) == 1
    assert step(0.1) == 0  # at the threshold the ramp holds
    assert adaptive_bit_step(0.5, threshold=0.0, max_step=4) == 1


def test_fixed_ramp_keeps_legacy_single_bit_steps():
    history, _ = self_improving_shor(
        initial_bit_length=8,
        max_gens=4,
        max_bit=20,
        empirical_passes=2,
        suite_window=1,
        initial_trials=2,
        adaptive_ramp=False,
        seed=3,
    )
    assert [r.bit_length for r in history] == [9, 10, 11, 12]
    assert all(r.bit_step == 1 for r in history)


def test_adaptive_ramp_advances_faster_than_one_bit():
    history, _ = self_improving_shor(
        initial_bit_length=8,
        max_gens=4,
        max_bit=30,
        empirical_passes=2,
        suite_window=1,
        initial_trials=2,
        adaptive_ramp=True,
        max_bit_step=3,
        ramp_time_threshold=1.0,  # tiny instances are far below this
        seed=3,
    )
    assert history[0].bit_step == 1  # no runtime measurement yet
    assert max(r.bit_step for r in history) == 3
    assert history[-1].bit_length > 8 + len(history)


def test_adaptive_ramp_holds_when_runtime_exceeds_threshold():
    history, _ = self_improving_shor(
        initial_bit_length=8,
        max_gens=3,
        max_bit=30,
        empirical_passes=2,
        suite_window=1,
        initial_trials=2,
        ramp_time_threshold=1e-12,  # every measurement looks expensive
        seed=3,
    )
    assert [r.bit_length for r in history] == [9, 9, 9]


def test_p_hat_is_ewma_smoothed_across_generations():
    alpha = 0.4
    history, _ = self_improving_shor(
        initial_bit_length=8,
        max_gens=4,
        max_bit=12,
        empirical_passes=2,
        suite_window=1,
        initial_trials=3,
        p_hat_alpha=alpha,
        seed=7,
    )
    raw = [r.analysis.raw_p_hat for r in history]
    for i, record in enumerate(history):
        assert record.analysis.p_hat == pytest.approx(ewma(raw[: i + 1], alpha))


def test_smoothing_can_be_disabled():
    history, _ = self_improving_shor(
        initial_bit_length=8,
        max_gens=3,
        max_bit=12,
        empirical_passes=2,
        suite_window=1,
        initial_trials=3,
        smooth_p_hat=False,
        seed=7,
    )
    assert all(r.analysis.p_hat == r.analysis.raw_p_hat for r in history)


def test_early_stop_terminates_on_plateau():
    # Pinning the trial count removes the only source of drift, so the loop
    # plateaus immediately once patience is satisfied.
    history, _ = self_improving_shor(
        initial_bit_length=8,
        max_gens=8,
        max_bit=10,
        empirical_passes=2,
        suite_window=1,
        initial_trials=5,
        min_trials=5,
        max_trials=5,
        early_stop=True,
        patience=1,
        stability_tol=1.0,
        seed=11,
    )
    assert len(history) == 2
    assert history[-1].converged
    assert not history[0].converged


def test_no_early_stop_runs_all_generations():
    history, _ = self_improving_shor(
        initial_bit_length=8,
        max_gens=5,
        max_bit=10,
        empirical_passes=2,
        suite_window=1,
        initial_trials=5,
        min_trials=5,
        max_trials=5,
        seed=11,
    )
    assert len(history) == 5
    assert not any(r.converged for r in history)


def test_method_tuning_explores_candidates():
    candidates = ["bsgs", "brent"]
    history, params = self_improving_shor(
        initial_bit_length=8,
        max_gens=4,
        max_bit=12,
        empirical_passes=2,
        suite_window=1,
        initial_trials=2,
        order_method="bsgs",
        tune_methods=True,
        candidate_methods=candidates,
        seed=5,
    )
    used = [r.order_method for r in history]
    assert used[0] == "bsgs"
    assert set(used) <= set(candidates)
    assert "brent" in used  # the unmeasured candidate is explored
    assert params.order_method in candidates
    assert all(r.improvement.new_method in candidates for r in history)


def test_method_tuning_disabled_keeps_requested_method():
    history, params = self_improving_shor(
        initial_bit_length=8,
        max_gens=2,
        max_bit=10,
        empirical_passes=2,
        suite_window=1,
        initial_trials=2,
        order_method="brent",
        seed=5,
    )
    assert all(r.order_method == "brent" for r in history)
    assert params.order_method == "brent"


def test_ucb_method_policy_is_reproducible():
    kwargs = dict(
        initial_bit_length=8,
        max_gens=3,
        max_bit=10,
        empirical_passes=1,
        suite_window=1,
        initial_trials=2,
        order_method="bsgs",
        tune_methods=True,
        candidate_methods=("bsgs", "brent"),
        method_policy="ucb",
        seed=19,
    )
    h1, p1 = self_improving_shor(**kwargs)
    h2, p2 = self_improving_shor(**kwargs)
    assert [r.primary_n for r in h1] == [r.primary_n for r in h2]
    assert [r.order_method for r in h1] == [r.order_method for r in h2]
    assert p1.order_method == p2.order_method


def test_order_steps_tuning_is_reproducible():
    kwargs = dict(
        initial_bit_length=8,
        max_gens=3,
        max_bit=10,
        empirical_passes=1,
        suite_window=1,
        initial_trials=2,
        tune_order_steps=True,
        seed=23,
    )
    h1, p1 = self_improving_shor(**kwargs)
    h2, p2 = self_improving_shor(**kwargs)
    assert [r.primary_n for r in h1] == [r.primary_n for r in h2]
    assert [
        r.improvement.new_max_order_steps for r in h1
    ] == [r.improvement.new_max_order_steps for r in h2]
    assert p1.max_order_steps == p2.max_order_steps


def test_default_candidate_methods_are_runnable():
    methods = default_candidate_methods()
    assert "bsgs" in methods and "brent" in methods
    for method in methods:
        run_empirical_subprocess([15], trials=1, order_method=method, seed=1)
