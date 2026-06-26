"""Command-line interface for agentflow.

Examples:
    python -m agentflow parse specs/life_framework.txt -o spec.json
    python -m agentflow list specs/life_framework.txt
    python -m agentflow run specs/life_framework.txt --flow flow_001
    python -m agentflow run spec.json --all --max-attempts 2
"""

from __future__ import annotations

import argparse
import json
import sys

from .agents import EchoAgent, Verifier
from .orchestrator import Orchestrator
from .parser import parse_file
from .schema import Spec


def _load_spec(path: str) -> Spec:
    """Load a Spec from either a raw notes file or a previously emitted JSON."""
    if path.endswith(".json"):
        with open(path, "r", encoding="utf-8") as handle:
            return Spec.from_json(handle.read())
    return parse_file(path)


def _cmd_parse(args: argparse.Namespace) -> int:
    spec = _load_spec(args.input)
    payload = spec.to_json()
    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(payload + "\n")
        print(
            f"Wrote {len(spec.components)} components and {len(spec.flows)} flows to {args.output}"
        )
    else:
        print(payload)
    return 0


def _cmd_list(args: argparse.Namespace) -> int:
    spec = _load_spec(args.input)
    print(f"# {len(spec.components)} components, {len(spec.flows)} flows\n")
    print("## Components")
    for name in sorted(spec.components):
        comp = spec.components[name]
        deps = f" <- {', '.join(comp.depends_on)}" if comp.depends_on else ""
        print(f"  [{comp.kind}] {name}{deps}")
    print("\n## Flows")
    for flow in spec.flows:
        print(f"  {flow.name}: {' -> '.join(flow.stages)}")
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    spec = _load_spec(args.input)
    orch = Orchestrator(
        spec,
        agent=EchoAgent(),
        verifier=Verifier(),
        max_attempts=args.max_attempts,
        stop_on_failure=not args.keep_going,
    )

    if args.all:
        reports = orch.run_all()
    elif args.flow:
        reports = [orch.run_flow_by_name(args.flow)]
    else:
        if not spec.flows:
            print("No flows found in spec.", file=sys.stderr)
            return 1
        reports = [orch.run_flow(spec.flows[0])]

    overall_ok = True
    for report in reports:
        print(report.summary)
        for stage in report.stages:
            marker = {"passed": "ok", "failed": "XX", "skipped": "--"}[stage.status]
            detail = ""
            if stage.outcome and not stage.passed and stage.outcome.failed_checks:
                detail = f"  ({stage.outcome.notes})"
            print(f"  [{marker}] {stage.component_name} x{stage.attempts}{detail}")
        overall_ok = overall_ok and report.passed

    if args.report:
        data = [
            {
                "flow": r.flow_name,
                "passed": r.passed,
                "stages": [
                    {
                        "component": s.component_name,
                        "status": s.status,
                        "attempts": s.attempts,
                    }
                    for s in r.stages
                ],
            }
            for r in reports
        ]
        with open(args.report, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
        print(f"\nWrote run report to {args.report}")

    return 0 if overall_ok else 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="agentflow",
        description="Turn architecture notes into agent-ready specs and run a self-verifying agent pipeline.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_parse = sub.add_parser("parse", help="Parse notes/JSON into a structured spec.")
    p_parse.add_argument("input", help="Path to notes (.txt) or an existing spec (.json).")
    p_parse.add_argument("-o", "--output", help="Write spec JSON here instead of stdout.")
    p_parse.set_defaults(func=_cmd_parse)

    p_list = sub.add_parser("list", help="List components and flows.")
    p_list.add_argument("input", help="Path to notes (.txt) or an existing spec (.json).")
    p_list.set_defaults(func=_cmd_list)

    p_run = sub.add_parser("run", help="Run agents over flows with verification gates.")
    p_run.add_argument("input", help="Path to notes (.txt) or an existing spec (.json).")
    p_run.add_argument("--flow", help="Name of a single flow to run (e.g. flow_001).")
    p_run.add_argument("--all", action="store_true", help="Run every flow.")
    p_run.add_argument("--max-attempts", type=int, default=3, help="Retries per stage (default 3).")
    p_run.add_argument(
        "--keep-going",
        action="store_true",
        help="Continue a flow even after a stage fails its gate.",
    )
    p_run.add_argument("--report", help="Write a JSON run report to this path.")
    p_run.set_defaults(func=_cmd_run)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except BrokenPipeError:
        # Downstream consumer (e.g. `head`) closed the pipe; exit quietly.
        try:
            sys.stdout.close()
        except Exception:
            pass
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
