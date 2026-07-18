"""Tests for shor_sim reporting (JSONL + trajectory helpers)."""

from __future__ import annotations

import json
from pathlib import Path

from shor_sim.loop import self_improving_shor
from shor_sim.reporting import (
    append_jsonl,
    generation_to_dict,
    plot_trajectories,
    print_trajectory_table,
)


def test_generation_to_dict_and_jsonl(tmp_path: Path):
    history, _ = self_improving_shor(
        initial_bit_length=8,
        max_gens=3,
        max_bit=10,
        empirical_passes=2,
        suite_window=2,
        seed=7,
        order_method="bsgs",
        initial_trials=5,
    )
    assert all(r.wall_time_s >= 0.0 for r in history)
    assert all(r.order_method == "bsgs" for r in history)

    payload = generation_to_dict(history[0])
    assert payload["generation"] == 1
    assert payload["order_method"] == "bsgs"
    assert "success_rate" in payload
    assert "quantum" in payload

    out = tmp_path / "run.jsonl"
    append_jsonl(out, history)
    lines = out.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 3
    parsed = [json.loads(line) for line in lines]
    assert parsed[0]["bit_length"] == history[0].bit_length
    assert parsed[-1]["generation"] == 3

    # Append is additive.
    append_jsonl(out, history[:1])
    assert len(out.read_text(encoding="utf-8").strip().splitlines()) == 4


def test_on_generation_callback_fires():
    seen = []
    history, _ = self_improving_shor(
        initial_bit_length=8,
        max_gens=2,
        max_bit=10,
        empirical_passes=2,
        seed=1,
        on_generation=seen.append,
    )
    assert len(seen) == len(history) == 2


def test_print_trajectory_table_smoke(capsys):
    history, _ = self_improving_shor(
        initial_bit_length=8,
        max_gens=2,
        max_bit=9,
        empirical_passes=2,
        seed=3,
    )
    print_trajectory_table(history)
    captured = capsys.readouterr().out
    assert "Self-Improvement Dynamics" in captured
    assert "Bits" in captured


def test_plot_trajectories_graceful(tmp_path: Path):
    history, _ = self_improving_shor(
        initial_bit_length=8,
        max_gens=2,
        max_bit=9,
        empirical_passes=2,
        seed=4,
    )
    path = tmp_path / "traj.png"
    result = plot_trajectories(history, path)
    # Either matplotlib wrote a file, or we got None with a soft fallback.
    if result is not None:
        assert result.exists()
        assert result.stat().st_size > 0
    else:
        assert not path.exists() or path.stat().st_size == 0
