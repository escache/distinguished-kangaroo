"""End-to-end demo: parse the uploaded framework, then run a verified pipeline.

Run from the repo root:

    python examples/run_life_framework.py
"""

from __future__ import annotations

import os

from agentflow import (
    EchoAgent,
    FlowPlanner,
    Harness,
    HarnessAgent,
    Orchestrator,
    RunContext,
    Verifier,
    build_catalog,
    generate_registry,
    lint,
    parse_file,
    to_agents_md,
)


def main() -> None:
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    spec = parse_file(os.path.join(here, "specs", "life_framework.txt"))

    print(f"Parsed {len(spec.components)} components and {len(spec.flows)} flows.\n")

    # Show a few flows that became executable pipelines.
    print("Sample flows:")
    for flow in spec.flows[:5]:
        print("  " + " -> ".join(flow.stages))
    print()

    # Lint surfaces structural issues an agent would otherwise trip over.
    report = lint(spec)
    print(
        f"Lint: {len(report.cycles)} cycle(s), {len(report.orphans)} orphan(s), "
        f"{len(report.undefined_references)} component(s) with undefined deps.\n"
    )

    # Export agent-ready context (the artifact a coding agent loads at repo root).
    agents_md = to_agents_md(spec, title="Life Framework")
    print(f"Generated AGENTS.md context ({len(agents_md)} chars).\n")

    # Example of enforcing an extra, project-specific contract on every node.
    def must_have_docstring(component, result):
        ok = '"""' in result.artifact
        return ok, "generated artifact must include a docstring"

    orch = Orchestrator(
        spec,
        agent=EchoAgent(),
        verifier=Verifier(custom_checks=[must_have_docstring]),
        max_attempts=2,
    )

    # Run the first non-trivial flow through the build+verify gates.
    flow = next((f for f in spec.flows if len(f.stages) >= 3), spec.flows[0])
    report = orch.run_flow(flow)
    print("[code-gen] " + report.summary)

    # --- The harness: every stage/action has a runnable process function ---
    catalog = build_catalog(spec)
    registry = generate_registry(spec)
    print(
        f"\nHarness registry: {len(registry)} process functions covering "
        f"{sum(len(e.aliases) for e in catalog)} action spellings.\n"
    )

    harness = Harness(spec)
    ctx = RunContext()
    run = harness.run_flow(flow, ctx)
    print("[harness] " + run.summary)

    # --- The agent: plan a goal into actions, then drive the harness ---
    agent = HarnessAgent(Harness(spec), planner=FlowPlanner())
    goal = "scan analyze and report on the security framework"
    achieved = agent.achieve(goal)
    print(f"\n[agent] goal: {goal!r}")
    print("[agent] plan: " + " -> ".join(achieved.plan[:6]))
    print("[agent] " + achieved.summary)


if __name__ == "__main__":
    main()
