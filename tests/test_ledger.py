"""Tests for the tamper-evident audit ledger (hash-chained run store)."""

from __future__ import annotations

from agentflow.runbook import from_dict as runbook_from_dict
from agentflow.runner import RunbookRunner
from agentflow.runstore import GENESIS_HASH, RunStore


def _sample_runbook():
    return runbook_from_dict(
        {
            "name": "deploy",
            "steps": [
                {"id": "set_env", "type": "set", "params": {"key": "env", "value": "prod"}},
                {"id": "build", "type": "noop"},
                {"id": "verify", "type": "check",
                 "params": {"ref": "set_env.env", "op": "equals", "value": "prod"}},
            ],
        }
    )


def _run(store: RunStore) -> str:
    record = RunbookRunner(store=store).run(_sample_runbook(), goal="ship it")
    return record.run_id


def test_chain_intact_for_clean_run():
    store = RunStore(":memory:")
    run_id = _run(store)

    result = store.verify_chain(run_id)
    assert result is not None
    assert result["ok"] is True
    assert result["broken_at"] is None
    assert result["steps"] == 3
    assert result["reason"] == "intact"
    # The recomputed head matches the head sealed on the run row.
    assert result["head"] == result["sealed_head"]
    assert result["head"] != GENESIS_HASH


def test_each_step_links_to_the_previous():
    store = RunStore(":memory:")
    run_id = _run(store)
    rows = store._conn.execute(
        "SELECT seq, prev_hash, hash FROM steps WHERE run_id=? ORDER BY seq", (run_id,)
    ).fetchall()
    assert rows[0]["prev_hash"] == GENESIS_HASH
    for earlier, later in zip(rows, rows[1:]):
        assert later["prev_hash"] == earlier["hash"]


def test_tampering_with_a_step_is_detected():
    store = RunStore(":memory:")
    run_id = _run(store)
    assert store.verify_chain(run_id)["ok"] is True

    # Silently rewrite the output of the middle step directly in the database,
    # exactly as an attacker (or a careless operator) editing the audit trail
    # after the fact would. The stored hash is left untouched.
    store._conn.execute(
        "UPDATE steps SET output=? WHERE run_id=? AND seq=1",
        ('{"noop": false}', run_id),
    )
    store._conn.commit()

    result = store.verify_chain(run_id)
    assert result["ok"] is False
    assert result["broken_at"] == 1
    assert "altered" in result["reason"]


def test_forging_a_hash_breaks_the_next_link():
    """Re-sealing a tampered row still breaks the chain at the *following* link."""
    store = RunStore(":memory:")
    run_id = _run(store)

    # Tamper with step 0's output AND recompute only its own hash to hide it.
    from agentflow.runstore import _canonical_payload, _hash_link

    row = store._conn.execute(
        "SELECT * FROM steps WHERE run_id=? AND seq=0", (run_id,)
    ).fetchone()
    forged_output = '{"forged": true}'
    forged_payload = _canonical_payload(
        run_id, 0, row["action"], row["type"], row["status"], row["attempts"],
        row["started_at"], row["finished_at"], forged_output, row["error"],
    )
    forged_hash = _hash_link(GENESIS_HASH, forged_payload)
    store._conn.execute(
        "UPDATE steps SET output=?, hash=? WHERE run_id=? AND seq=0",
        (forged_output, forged_hash, run_id),
    )
    store._conn.commit()

    # Step 0 verifies in isolation, but step 1 still points at the *old* hash,
    # so the chain is detectably broken at seq 1.
    result = store.verify_chain(run_id)
    assert result["ok"] is False
    assert result["broken_at"] == 1


def test_deleting_a_step_breaks_the_seal():
    store = RunStore(":memory:")
    run_id = _run(store)
    store._conn.execute("DELETE FROM steps WHERE run_id=? AND seq=2", (run_id,))
    store._conn.commit()

    result = store.verify_chain(run_id)
    # The remaining links are internally consistent, but the run's sealed head
    # no longer matches the (now-shorter) chain.
    assert result["ok"] is False
    assert result["broken_at"] is None
    assert result["head"] != result["sealed_head"]


def test_verify_unknown_run_returns_none():
    store = RunStore(":memory:")
    assert store.verify_chain("does-not-exist") is None


def test_get_run_includes_integrity():
    store = RunStore(":memory:")
    run_id = _run(store)
    run = store.get_run(run_id)
    assert run["integrity"]["ok"] is True
    assert run["chain_head"] == run["integrity"]["head"]
