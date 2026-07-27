"""Tests for published GPU throughput and cost estimates."""

from kangaroo_solver.gpu_cost import (
    GPU_THROUGHPUT_PROFILES,
    PLAYBOOK_COMPLETION_FACTOR,
    VULTR_GPU_PLANS,
    estimate_batch,
)


def test_published_gpu_profiles():
    assert GPU_THROUGHPUT_PROFILES == {"RTX 4090": 8.0e9, "RTX 3090": 4.0e9}


def test_completion_factor_scales_raw_estimate():
    raw = estimate_batch([2**45])
    conservative = estimate_batch(
        [2**45], completion_factor=PLAYBOOK_COMPLETION_FACTOR,
    )
    assert conservative["wall_hours"] == round(
        raw["wall_hours"] * PLAYBOOK_COMPLETION_FACTOR, 1,
    )
    assert conservative["cost_usd"] is None


def test_unpriced_published_profile_has_no_cost():
    estimate = estimate_batch([2**45], gpu_name="RTX 3090")
    assert estimate["throughput_source"]
    assert estimate["cost_usd"] is None


def test_vultr_catalog_keeps_availability_separate():
    plans = {plan.plan_id: plan for plan in VULTR_GPU_PLANS}
    assert plans["vbm-112c-2048gb-8-a100-gpu"].hourly_usd == 20.62
    assert plans["vbm-112c-2048gb-8-a100-gpu"].available
    assert not plans["vbm-112c-2048gb-8-h100-gpu"].available
