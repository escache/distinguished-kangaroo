"""Demo the runbook wedge: execute a real runbook and query the run store.

    python examples/run_runbook.py
"""

from __future__ import annotations

import os

from agentflow import RunbookRunner, RunStore, load_runbook


def main() -> None:
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    runbook = load_runbook(os.path.join(here, "examples", "deploy_runbook.json"))

    problems = runbook.validate()
    print(f"Runbook: {runbook.name} ({len(runbook.steps)} steps), problems={problems}\n")

    # In-memory store for the demo (use a file path to persist across runs).
    store = RunStore(":memory:")
    runner = RunbookRunner(store=store)

    # Run it twice to show the audit trail accumulating.
    for _ in range(2):
        record = runner.run(runbook, goal="ship 1.4.2")
        print(record.summary)

    print("\n--- persisted runs (audit trail) ---")
    for run in store.list_runs():
        print(f"  {run['id']}  {run['status']}  {run['runbook']}  {run.get('duration_s')}s")

    print("\n--- last run detail ---")
    last = store.list_runs(limit=1)[0]
    detail = store.get_run(last["id"])
    for step in detail["steps"]:
        out = step.get("output")
        snippet = ""
        if isinstance(out, dict) and "stdout" in out:
            snippet = f"  stdout={out['stdout'].strip()!r}"
        print(f"  [{step['status']}] {step['action']} ({step['type']}){snippet}")

    print("\n--- stats (flywheel seed) ---")
    print(store.stats())
    store.close()


if __name__ == "__main__":
    main()
