"""Tests for the C-Theory self-improvement loop (ctheory_sim)."""

from __future__ import annotations

from ctheory_sim.analysis import AnalysisResult, analyse, optimal_delta2_hints
from ctheory_sim.empirical import EmpiricalRecord, build_test_suite, run_empirical_subprocess, success_rate
from ctheory_sim.improvement import Parameters, improve_parameters
from ctheory_sim.loop import self_improving_ctheory


def _record(success: bool, elapsed: float = 0.01) -> EmpiricalRecord:
    return EmpiricalRecord(
        n=105,
        tier="focus",
        success=success,
        r2_job_hit=success,
        delta2_hint_hit=success,
        c1_order_hit=success,
        elapsed=elapsed,
    )


def test_empirical_subprocess_runs():
    suite = build_test_suite(min_n=105, max_n=130, suite_window=2)
    assert suite
    records = run_empirical_subprocess(suite, tier="normal", max_delta2=16)
    assert len(records) == len(suite)
    assert 0.0 <= success_rate(records) <= 1.0


def test_analyse_wilson_bound():
    records = [_record(True)] * 8 + [_record(False)] * 2
    result = analyse(records, p_target=0.85, conservative=True)
    assert result.n_records == 10
    assert result.success_rate == 0.8
    assert result.p_hat <= result.success_rate
    assert result.optimal_delta2_hints >= 8


def test_optimal_delta2_increases_when_low_success():
    low = optimal_delta2_hints(0.3, p_target=0.85)
    high = optimal_delta2_hints(0.9, p_target=0.85)
    assert low > high


def test_improve_increase_when_below_target():
    analysis = AnalysisResult(
        n_records=10,
        success_rate=0.3,
        r2_hit_rate=0.5,
        delta2_hit_rate=0.4,
        c1_hit_rate=0.9,
        p_hat=0.25,
        optimal_delta2_hints=24,
        optimal_r2_pct=0.05,
        p_target=0.85,
        mean_time=0.01,
        std_time=0.0,
        estimated_slots=150,
    )
    current = Parameters(max_delta2_hints=16, r2_pct=0.03)
    result = improve_parameters(current, analysis)
    assert result.new_params.max_delta2_hints >= current.max_delta2_hints
    assert "increase" in result.reason


def test_improve_stable_at_target():
    analysis = AnalysisResult(
        n_records=10,
        success_rate=0.9,
        r2_hit_rate=0.95,
        delta2_hit_rate=0.9,
        c1_hit_rate=0.95,
        p_hat=0.88,
        optimal_delta2_hints=16,
        optimal_r2_pct=0.03,
        p_target=0.85,
        mean_time=0.001,
        std_time=0.0,
        estimated_slots=96,
    )
    current = Parameters(max_delta2_hints=16, r2_pct=0.03, max_slots=96)
    result = improve_parameters(current, analysis)
    assert result.new_params.max_delta2_hints == 16
    assert "stable" in result.reason


def test_self_improving_loop_runs():
    history, params = self_improving_ctheory(
        initial_min_n=67,
        max_min_n=75,
        max_n=130,
        max_gens=4,
        suite_window=2,
    )
    assert len(history) >= 1
    for record in history:
        assert record.generation >= 1
        assert record.analysis.n_records >= 1
        assert record.params.max_delta2_hints >= 8
    assert params.max_delta2_hints >= 8


def test_self_improving_loop_ramps_min_n():
    history, _ = self_improving_ctheory(
        initial_min_n=67,
        max_min_n=105,
        max_n=130,
        max_gens=6,
        suite_window=2,
    )
    min_ns = [r.min_n for r in history]
    assert min_ns == sorted(min_ns)
    assert min_ns[0] == 67
    assert min_ns[-1] <= 105
