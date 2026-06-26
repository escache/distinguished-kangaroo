from shor_sim.analysis import AnalysisResult
from shor_sim.improvement import improve_parameters


def _analysis(p_hat, optimal, mean_time=0.001, p_target=0.92):
    # Aggregate success is derived from p_hat and the current trial count, so the
    # per-attempt success_rate field is informational here.
    return AnalysisResult(
        n_records=100,
        success_rate=p_hat,
        p_hat=p_hat,
        optimal_trials=optimal,
        p_target=p_target,
        mean_time=mean_time,
        std_time=0.0,
        mean_order=4.0,
    )


def test_increase_when_below_target():
    # Low per-attempt probability with a single trial -> aggregate below target.
    a = _analysis(p_hat=0.02, optimal=200)
    res = improve_parameters(1, a)
    assert res.new_trials == 200
    assert res.delta > 0
    assert "increase" in res.reason


def test_align_up_to_optimum():
    # Aggregate already high but still below the conservative optimum.
    a = _analysis(p_hat=0.5, optimal=120)
    res = improve_parameters(60, a)
    assert res.new_trials == 120
    assert "align" in res.reason


def test_decrease_when_overprovisioned_and_slow():
    a = _analysis(p_hat=0.5, optimal=50, mean_time=0.5)
    res = improve_parameters(200, a)
    assert a.optimal_trials <= res.new_trials < 200
    assert "decrease" in res.reason


def test_stable_when_at_optimum():
    a = _analysis(p_hat=0.5, optimal=100, mean_time=0.0001)
    res = improve_parameters(100, a)
    assert res.new_trials == 100
    assert res.delta == 0


def test_infinite_optimum_clamped():
    a = _analysis(p_hat=0.001, optimal=float("inf"))
    res = improve_parameters(30, a, max_trials=1000)
    assert res.new_trials == 1000
