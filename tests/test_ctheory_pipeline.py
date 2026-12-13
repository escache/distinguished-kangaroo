"""Tests for C-Theory hunt prioritization and slot export."""

from __future__ import annotations

from kangaroo_solver.ctheory import (
    decompose_level1,
    decompose_level2,
    d1_kangaroo_budget_for_slot,
    reconstruct_k,
)
from kangaroo_solver.puzzle_db import get_puzzle, load_puzzles
from kangaroo_solver.research import (
    DEFAULT_DELTA2_HINTS_MAX,
    build_research_jobs,
    sequence_delta2_gap5_predict,
    strategic_delta2_hints,
)
from kangaroo_solver.wrapped_export import build_focus_slots, build_wrapped_slots, cap_slots_diverse, tier_r2_pct


def test_focus_tier_uses_normal_r2_window():
    assert tier_r2_pct("focus") == 0.03


def test_decompose_roundtrip_known_keys():
    for p in load_puzzles():
        if not p.private_key or p.number < 67:
            continue
        k = int(p.private_key, 16)
        r1, c1, d1 = decompose_level1(k)
        assert reconstruct_k(r1, c1, d1) == k


def test_focus_jobs_include_fused_window_for_130():
    jobs = build_research_jobs(130, tier_r2_pct("focus"))
    p = get_puzzle(130)
    assert p and p.private_key
    k = int(p.private_key, 16)
    r1, _, _ = decompose_level1(k)
    r2, c2, _ = decompose_level2(r1)
    assert (r2, c2) in {(j[1], j[2]) for j in jobs}


def test_focus_blind_simulation_hits_105():
    """Focus tier recovers R2 blind but not leaked Δ2 for N=105."""
    from backtest_hunt_pipeline import simulate_one

    p = get_puzzle(105)
    assert p and p.private_key
    k = int(p.private_key, 16)
    result = simulate_one(105, k, tier="focus", exclude_n=105)
    assert result.r2_job_hit
    assert not result.delta2_hint_hit


def test_focus_slots_include_linreg_r2_for_130():
    p = get_puzzle(130)
    assert p and p.private_key
    k = int(p.private_key, 16)
    r1, _, _ = decompose_level1(k)
    r2, _, _ = decompose_level2(r1)
    from kangaroo_solver.ctheory import r2_linreg

    linreg = int(r2_linreg(130))
    slots = build_focus_slots(130, max_slots=128)
    assert linreg in {s["r2"] for s in slots}
    assert abs(linreg - r2) < abs(linreg - 20642)


def test_cap_slots_diverse_prefers_primary():
    slots = [
        {"priority": 0, "r2": 100, "c2": 0, "delta2": 0, "c1": 0, "r2_label": "fused"},
        {"priority": 1, "r2": 100, "c2": 0, "delta2": 1, "c1": 0, "r2_label": "fused"},
    ] + [
        {"priority": 50 + i, "r2": 200 + i, "c2": 0, "delta2": i, "c1": 0, "r2_label": "fused_window"}
        for i in range(20)
    ]
    capped = cap_slots_diverse(slots, 5)
    assert len(capped) == 5
    assert capped[0]["r2_label"] == "fused"


def test_strategic_delta2_true_is_leak_not_prediction():
    for n in (105, 110, 125, 130):
        p = get_puzzle(n)
        assert p and p.private_key
        k = int(p.private_key, 16)
        r1, _, _ = decompose_level1(k)
        r2, c2, delta2 = decompose_level2(r1)
        hints = strategic_delta2_hints(r2, c2, p.range_min, p.range_max, n)
        assert delta2 in hints
        assert hints.index(delta2) < DEFAULT_DELTA2_HINTS_MAX
        loo_hints = strategic_delta2_hints(
            r2, c2, p.range_min, p.range_max, n, exclude_n=n,
        )
        assert delta2 not in loo_hints[:DEFAULT_DELTA2_HINTS_MAX]


def test_gap5_delta2_predict_for_130():
    p = get_puzzle(130)
    assert p and p.private_key
    k = int(p.private_key, 16)
    r1, _, _ = decompose_level1(k)
    r2, c2, delta2 = decompose_level2(r1)
    pred = sequence_delta2_gap5_predict(130, r2, c2)
    assert pred is not None
    assert pred in strategic_delta2_hints(r2, c2, p.range_min, p.range_max, 130)


def test_gap5_branch_deprioritizes_delta2_zero_for_135():
    """Δ2=0 from R1_lo must not crowd out gap-5 predict in top-16 export hints."""
    p = get_puzzle(135)
    assert p
    hints = strategic_delta2_hints(31704, 0, p.range_min, p.range_max, 135)
    pred = sequence_delta2_gap5_predict(135, 31704, 0)
    assert pred is not None
    assert hints[0] == pred
    assert 0 not in hints[:DEFAULT_DELTA2_HINTS_MAX]


def test_no_trailing_minimal_uses_gap5():
    from kangaroo_solver.wrapped_export import build_minimal_slots
    from kangaroo_solver.research import trailing_decomp, sequence_r2_gap5_predict

    tr2, _, _, _ = __import__(
        "kangaroo_solver.research", fromlist=["trailing_prime_hypothesis"]
    ).trailing_prime_hypothesis()
    gap = sequence_r2_gap5_predict(135)

    with_tr = build_minimal_slots(135, include_trailing=True)[0]
    no_tr = build_minimal_slots(135, include_trailing=False)[0]

    assert with_tr["r2_label"] == "trailing_prime"
    assert with_tr["r2"] == tr2
    assert no_tr["r2_label"] == "gap5_prime"
    assert no_tr["r2"] == gap
    assert no_tr["r2"] != tr2


def test_no_trailing_focus_excludes_trailing_r2():
    from kangaroo_solver.wrapped_export import build_focus_slots
    from kangaroo_solver.research import trailing_decomp

    tr2, _, _ = trailing_decomp()
    slots = build_focus_slots(135, max_slots=64, include_trailing=False)
    labels = {s.get("r2_label") for s in slots}
    r2s = {s["r2"] for s in slots}

    assert "trailing_prime" not in labels
    assert "trailing" not in labels
    assert tr2 not in r2s
    assert any("gap5" in (lb or "") or lb == "fused" for lb in labels)


def test_focus_135_uses_c2_zero_and_strategic_delta2():
    """Focus tier for #135 should not burn slots on C2=1,2 with Δ2=0."""
    slots = build_focus_slots(135, max_slots=128, include_trailing=False)
    zeros = [s for s in slots if s["delta2"] == 0]
    non_c2_zero = [s for s in slots if s["c2"] != 0]

    assert len(non_c2_zero) == 0
    assert len(zeros) <= 4
    assert slots[0]["delta2"] > 0
    assert all(s["c2"] == 0 for s in slots)


def test_gap5_delta2_predict_fallback_when_c2_differs():
    pred0 = sequence_delta2_gap5_predict(135, 31704, 0)
    pred1 = sequence_delta2_gap5_predict(135, 31704, 1)
    assert pred0 is not None
    assert pred1 is not None
    assert pred1 == pred0


def test_d1_budget_for_slot_matches_full_at_135():
    slots = build_wrapped_slots(135, 0.03, delta2_mode="strategic", max_slots=1)
    s = slots[0]
    lo, d1_hi, steps = d1_kangaroo_budget_for_slot(
        s["r1"], s["c1"], s["range_min"], s["range_max"], n=135, d1_pct=0.0, for_gpu=True,
    )
    assert lo == 0
    assert d1_hi == s["r1"] * s["r1"] - 1
    assert steps > 0


def test_d1_window_reduces_width_for_135():
    from kangaroo_solver.ctheory import d1_kangaroo_budget_for_slot, puzzle_bounded_d1
    from kangaroo_solver.research import d1_linreg_ratio

    p = get_puzzle(135)
    assert p
    r1 = 31867740595564
    c1 = 2
    full_lo, full_hi = puzzle_bounded_d1(r1, c1, p.range_min, p.range_max)
    full_w = full_hi - full_lo + 1
    win_lo, win_hi, _ = d1_kangaroo_budget_for_slot(
        r1, c1, p.range_min, p.range_max, n=135, d1_pct=0.05, for_gpu=True,
    )
    win_w = win_hi - win_lo + 1
    assert win_w.bit_length() < full_w.bit_length()
    assert win_w / full_w <= 0.11
    lr = d1_linreg_ratio(135)
    assert lr is not None
    assert 0.6 < lr < 0.9


def test_d1_linreg_window_hits_130():
    from kangaroo_solver.ctheory import decompose_level1, d1_window_bounds

    p = get_puzzle(130)
    assert p and p.private_key
    k = int(p.private_key, 16)
    r1, c1, d1 = decompose_level1(k)
    from kangaroo_solver.research import d1_linreg_ratio

    center = int(d1_linreg_ratio(130) * r1 * r1)
    lo, hi = d1_window_bounds(r1, c1, p.range_min, p.range_max, center, 0.10)
    assert lo <= d1 <= hi
