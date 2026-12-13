from shor_sim.analysis import AnalysisResult
from shor_sim.improvement import MethodStats, improve_parameters, select_method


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


def test_method_untouched_without_candidates():
    a = _analysis(p_hat=0.5, optimal=100)
    res = improve_parameters(100, a, current_method="bsgs")
    assert res.old_method == "bsgs"
    assert res.new_method == "bsgs"
    assert "disabled" in res.method_reason


def test_method_search_explores_unmeasured_candidates():
    a = _analysis(p_hat=0.5, optimal=100)
    stats = {"bsgs": MethodStats("bsgs", samples=1, mean_time=0.01, p_hat=0.5)}
    res = improve_parameters(
        100,
        a,
        current_method="bsgs",
        method_stats=stats,
        candidate_methods=("bsgs", "brent"),
    )
    assert res.new_method == "brent"
    assert "explore" in res.method_reason


def test_method_search_picks_fastest_feasible():
    a = _analysis(p_hat=0.5, optimal=100)
    stats = {
        "bsgs": MethodStats("bsgs", samples=2, mean_time=0.01, p_hat=0.5),
        "brent": MethodStats("brent", samples=2, mean_time=0.002, p_hat=0.5),
        "kangaroo": MethodStats("kangaroo", samples=2, mean_time=0.001, p_hat=0.0),
    }
    res = improve_parameters(
        100,
        a,
        current_method="bsgs",
        method_stats=stats,
        candidate_methods=tuple(stats),
    )
    # kangaroo is fastest but never succeeds, so the feasible optimum is brent.
    assert res.new_method == "brent"
    assert "exploit" in res.method_reason


def test_method_search_falls_back_to_most_reliable():
    stats = {
        "bsgs": MethodStats("bsgs", samples=2, mean_time=0.01, p_hat=0.001),
        "brent": MethodStats("brent", samples=2, mean_time=0.002, p_hat=0.0),
    }
    method, reason = select_method(
        "brent", stats, candidates=tuple(stats), trials=2, p_target=0.92
    )
    assert method == "bsgs"
    assert "fallback" in reason


def test_method_search_stable_when_current_is_best():
    stats = {
        "bsgs": MethodStats("bsgs", samples=3, mean_time=0.001, p_hat=0.9),
        "brent": MethodStats("brent", samples=3, mean_time=0.01, p_hat=0.9),
    }
    method, reason = select_method(
        "bsgs", stats, candidates=tuple(stats), trials=10, p_target=0.92
    )
    assert method == "bsgs"
    assert reason.startswith("stable")


def test_ucb_explores_unmeasured_candidates_first():
    stats = {"bsgs": MethodStats("bsgs", samples=1, mean_time=0.01, p_hat=0.5)}
    method, reason = select_method(
        "bsgs",
        stats,
        candidates=("bsgs", "brent", "kangaroo"),
        trials=10,
        p_target=0.92,
        method_policy="ucb",
    )
    assert method == "brent"
    assert "explore" in reason


def test_ucb_prefers_fastest_feasible_deterministically():
    stats = {
        "bsgs": MethodStats("bsgs", samples=3, mean_time=0.01, p_hat=0.5),
        "brent": MethodStats("brent", samples=3, mean_time=0.002, p_hat=0.5),
        "kangaroo": MethodStats("kangaroo", samples=3, mean_time=0.001, p_hat=0.0),
    }
    choices = [
        select_method(
            "bsgs",
            stats,
            candidates=tuple(stats),
            trials=10,
            p_target=0.92,
            method_policy="ucb",
        )
        for _ in range(2)
    ]
    assert choices[0] == choices[1]
    assert choices[0][0] == "brent"
    assert "ucb" in choices[0][1]


def test_ucb_falls_back_deterministically_when_no_method_is_feasible():
    stats = {
        "brent": MethodStats("brent", samples=2, mean_time=0.002, p_hat=0.0),
        "bsgs": MethodStats("bsgs", samples=2, mean_time=0.01, p_hat=0.001),
    }
    method, reason = select_method(
        "brent",
        stats,
        candidates=("brent", "bsgs"),
        trials=2,
        p_target=0.92,
        method_policy="ucb",
    )
    assert method == "brent"
    assert "ucb" in reason


def test_order_steps_tuning_shrinks_when_healthy_and_slow():
    res = improve_parameters(
        10,
        _analysis(0.9, 10, mean_time=0.5),
        current_max_order_steps=10,
        tune_order_steps=True,
        high_runtime_threshold=0.05,
    )
    assert res.new_max_order_steps == 7
    assert "decrease" in res.order_steps_reason


def test_order_steps_tuning_grows_when_aggregate_success_is_low():
    res = improve_parameters(
        1,
        _analysis(0.01, 100),
        current_max_order_steps=2,
        tune_order_steps=True,
    )
    assert res.new_max_order_steps == 3
    assert "increase" in res.order_steps_reason


def test_order_steps_tuning_initializes_from_mean_order_when_uncapped():
    res = improve_parameters(
        10,
        _analysis(0.5, 10),
        current_max_order_steps=None,
        mean_order=4.0,
        tune_order_steps=True,
    )
    assert res.new_max_order_steps == 16
    assert "initialize" in res.order_steps_reason


def test_order_steps_tuning_is_untouched_when_disabled():
    res = improve_parameters(
        10,
        _analysis(0.01, 100),
        current_max_order_steps=7,
    )
    assert res.old_max_order_steps == 7
    assert res.new_max_order_steps == 7
    assert "disabled" in res.order_steps_reason


def test_method_stats_updates_are_exponentially_weighted():
    stat = MethodStats("bsgs").updated(1.0, 0.4)
    assert stat.samples == 1 and stat.mean_time == 1.0 and stat.p_hat == 0.4
    stat = stat.updated(0.0, 0.8, alpha=0.5)
    assert stat.samples == 2
    assert stat.mean_time == 0.5
    assert abs(stat.p_hat - 0.6) < 1e-9
