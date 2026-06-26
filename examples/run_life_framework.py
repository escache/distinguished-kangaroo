"""End-to-end demo: parse the uploaded framework, then run a verified pipeline.

Run from the repo root:

    python examples/run_life_framework.py
"""

from __future__ import annotations

import os

from agentflow import EchoAgent, Orchestrator, Verifier, parse_file


def main() -> None:
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    spec = parse_file(os.path.join(here, "specs", "life_framework.txt"))

    print(f"Parsed {len(spec.components)} components and {len(spec.flows)} flows.\n")

    # Show a few flows that became executable pipelines.
    print("Sample flows:")
    for flow in spec.flows[:5]:
        print("  " + " -> ".join(flow.stages))
    print()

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
    print(report.summary)
    for stage in report.stages:
        print(f"  [{stage.status}] {stage.component_name} (attempts={stage.attempts})")


if __name__ == "__main__":
    main()
