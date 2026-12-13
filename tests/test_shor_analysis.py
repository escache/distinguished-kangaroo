import math

import pytest

from shor_sim.analysis import analyse, ewma, optimal_trial_count
from shor_sim.empirical import EmpiricalRecord


def test_optimal_trial_count_closed_form():
    # 1 - (1 - p)^k >= p_target.
    p_hat = 0.5
    p_target = 0.92
    k = optimal_trial_count(p_hat, p_target)
    assert 1 - (1 - p_hat) ** k >= p_target
    assert 1 - (1 - p_hat) ** (k - 1) < p_target


def test_optimal_trial_count_matches_formula():
    p_hat, p_target = 0.3, 0.92
    expected = math.ceil(math.log(1 - p_target) / math.log(1 - p_hat))
    assert optimal_trial_count(p_hat, p_target) == expected


def test_optimal_trial_count_edges():
    assert optimal_trial_count(1.0) == 1
    assert optimal_trial_count(0.0) == math.inf


def test_optimal_trial_count_invalid_target():
    with pytest.raises(ValueError):
        optimal_trial_count(0.5, 1.5)


def _records(n_success, n_fail, *, shortcut=False, elapsed=0.001, order=4):
    recs = []
    for _ in range(n_success):
        recs.append(
            EmpiricalRecord(15, True, elapsed, order, shortcut, "ok")
        )
    for _ in range(n_fail):
        recs.append(
            EmpiricalRecord(15, False, elapsed, order, shortcut, "fail")
        )
    return recs


def test_analyse_basic_stats():
    recs = _records(8, 2)
    result = analyse(recs, p_target=0.92, conservative=False)
    assert result.n_records == 10
    assert result.success_rate == pytest.approx(0.8)
    assert result.p_hat == pytest.approx(0.8)
    assert result.mean_order == pytest.approx(4.0)
    assert result.optimal_trials == optimal_trial_count(0.8, 0.92)


def test_analyse_conservative_lowers_p_hat():
    recs = _records(8, 2)
    plain = analyse(recs, conservative=False).p_hat
    conservative = analyse(recs, conservative=True).p_hat
    assert conservative < plain


def test_analyse_excludes_shortcuts_for_p_hat():
    # All successes are classical shortcuts; genuine runs all fail.
    recs = _records(5, 0, shortcut=True) + _records(0, 5, shortcut=False)
    result = analyse(recs, conservative=False)
    # Overall success rate reflects everything...
    assert result.success_rate == pytest.approx(0.5)
    # ...but p_hat is estimated only from the genuine (failing) runs.
    assert result.p_hat == pytest.approx(1e-6)


def test_ewma_weights_recent_samples():
    assert ewma([]) is None
    assert ewma([0.4]) == pytest.approx(0.4)
    assert ewma([0.0, 1.0], alpha=0.5) == pytest.approx(0.5)
    assert ewma([0.0, 1.0], alpha=1.0) == pytest.approx(1.0)
    # A noisy spike moves the average only partway.
    assert ewma([0.5, 0.5, 0.1], alpha=0.2) == pytest.approx(0.42)


def test_ewma_rejects_invalid_alpha():
    with pytest.raises(ValueError):
        ewma([0.5], alpha=0.0)


def test_analyse_smooths_p_hat_toward_prior():
    recs = _records(2, 8)  # noisy low batch
    plain = analyse(recs, conservative=False)
    smoothed = analyse(recs, conservative=False, prior_p_hat=0.8, alpha=0.5)
    assert plain.p_hat == pytest.approx(0.2)
    assert smoothed.raw_p_hat == pytest.approx(0.2)
    assert smoothed.p_hat == pytest.approx(0.5)
    # A higher smoothed p_hat implies fewer trials are demanded.
    assert smoothed.optimal_trials < plain.optimal_trials
    assert smoothed.optimal_trials == optimal_trial_count(0.5, smoothed.p_target)


def test_analyse_alpha_one_ignores_prior():
    recs = _records(2, 8)
    result = analyse(recs, conservative=False, prior_p_hat=0.9, alpha=1.0)
    assert result.p_hat == pytest.approx(result.raw_p_hat)


def test_analyse_empty():
    result = analyse([])
    assert result.n_records == 0
    assert result.success_rate == 0.0
