"""Tests for confidence-backed tier guidance."""

from kangaroo_solver.confidence import (
    COMPLETION_FACTOR,
    HIGH_N_R2_HIT_RATES,
    PUZZLE135_TRAILING_R2,
    TIER_R2_HIT_RATES,
    recommend_tier,
    tier_guidance_lines,
)


def test_recommend_tier_by_goal():
    assert recommend_tier(goal="gpu_hunt") == "focus"
    assert recommend_tier(goal="blind_backtest") == "normal"
    assert recommend_tier(goal="budget_smoke") == "minimal"


def test_hit_rates_from_backtest():
    assert TIER_R2_HIT_RATES["normal"] == 0.674
    assert HIGH_N_R2_HIT_RATES["normal"] == 0.833
    assert TIER_R2_HIT_RATES["focus"] < TIER_R2_HIT_RATES["normal"]


def test_puzzle135_trailing_anchor():
    assert PUZZLE135_TRAILING_R2 == 32_003


def test_completion_factor_reasonable():
    assert 2.0 <= COMPLETION_FACTOR <= 4.0


def test_guidance_mentions_trailing():
    text = "\n".join(tier_guidance_lines())
    assert "32003" in text.replace(",", "")
    assert "d1_kangaroo" in text
