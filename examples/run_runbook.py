"""Demo the runbook wedge: execute a real runbook and query the run store.

    python examples/run_runbook.py
"""

from __future__ import annotations

import os

from agentflow import RunbookRunner, RunStore, load_runbook, write_html


def main() -> None:
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    examples = os.path.join(here, "examples")
    deploy = load_runbook(os.path.join(examples, "deploy_runbook.json"))
    incident = load_runbook(os.path.join(examples, "incident_runbook.json"))

    print(f"Runbooks: {deploy.name} ({len(deploy.steps)}), {incident.name} ({len(incident.steps)})\n")

    # File-backed store so the dashboard reflects a real, persisted audit trail.
    db_path = os.path.join(here, "runs.db")
    store = RunStore(db_path)
    runner = RunbookRunner(store=store)

    # A few runs to populate the audit trail.
    for _ in range(2):
        print(runner.run(deploy, goal="ship 1.4.2").summary)
    print(runner.run(incident, goal="SEV2 checkout-api").summary)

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

    # Emit the dashboard: the system-of-record made visible.
    dash_path = os.path.join(here, "dashboard.html")
    write_html(store, dash_path, title="Ops run history")
    print(f"\nWrote dashboard to {dash_path}")
    print("Tip: live view with  python -m agentflow dashboard --store runs.db --serve")
    store.close()


if __name__ == "__main__":
    main()
