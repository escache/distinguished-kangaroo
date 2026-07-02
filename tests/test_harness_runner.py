"""Tests for persisted harness execution."""

from __future__ import annotations

from pathlib import Path

from agentflow.af_compile import compile_file
from agentflow.harness import Harness
from agentflow.runner import HarnessRunner
from agentflow.runstore import RunStore

ROOT = Path(__file__).resolve().parents[1]


def test_harness_runner_persists_af_run(tmp_path):
    store = RunStore(str(tmp_path / "runs.db"))
    bundle = compile_file(str(ROOT / "examples" / "deploy.af"))
    harness = Harness(bundle.spec, registry=bundle.registry, guard=bundle.guard)
    runner = HarnessRunner(store=store)
    record = runner.run_flow(
        harness,
        "deploy",
        run_type="af",
        source="examples/deploy.af",
        params={"version": "1.4.2"},
    )
    assert record.passed
    run = store.get_run(record.run_id)
    assert run is not None
    assert run["run_type"] == "af"
    assert len(run["steps"]) == 6
    assert run["integrity"]["ok"]


def test_evidence_bundle_export(tmp_path):
    from agentflow.evidence import export_evidence_bundle

    store = RunStore(str(tmp_path / "runs.db"))
    bundle = compile_file(str(ROOT / "examples" / "deploy_fail.af"))
    harness = Harness(bundle.spec, registry=bundle.registry, stop_on_failure=True)
    record = HarnessRunner(store=store).run_flow(harness, "deploy_fail", run_type="af")
    run = store.get_run(record.run_id)
    path = export_evidence_bundle(
        run,
        tmp_path / "evidence.zip",
        signing_key="test-signing-key",
    )
    assert Path(path).is_file()
