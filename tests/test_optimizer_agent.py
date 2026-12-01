import json

from shor_sim.optimizer_agent import OptimizerPolicy, run_optimizer


def test_optimizer_runs_bounded_cycles_and_writes_ledger(tmp_path):
    policy = OptimizerPolicy(
        cycles=2,
        generations_per_cycle=3,
        initial_bits=8,
        max_bits=10,
        initial_trials=2,
        empirical_passes=1,
        suite_window=1,
        candidates=("bsgs", "brent"),
        seed=4,
    )
    ledger = tmp_path / "agent.jsonl"
    cycles = run_optimizer(policy, ledger=ledger)
    assert len(cycles) == 2
    assert all(c.selected_method in {"bsgs", "brent"} for c in cycles)
    assert all(c.logical_qubits >= 2 * c.final_bits for c in cycles)
    assert all(item.generations >= 2 for item in cycles[-1].observations)
    saved = [json.loads(line) for line in ledger.read_text().splitlines()]
    assert [item["cycle"] for item in saved] == [1, 2]


def test_optimizer_rejects_empty_candidate_set():
    # Rust is optional; use an impossible candidate deterministically.
    policy = OptimizerPolicy(candidates=("not-a-method",))
    try:
        run_optimizer(policy)
    except ValueError as exc:
        assert "no requested" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expected unavailable candidates to fail")
