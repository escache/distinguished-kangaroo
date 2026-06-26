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
from .analysis import CycleError, lint
from .exporters import to_agents_md, to_markdown, to_mermaid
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


def _cmd_lint(args: argparse.Namespace) -> int:
    spec = _load_spec(args.input)
    report = lint(spec)

    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        print(f"Components: {report.component_count}   Flows: {report.flow_count}")
        print("\nComponents by kind:")
        for kind, count in report.kinds.items():
            print(f"  {kind}: {count}")
        print(f"\nCycles: {len(report.cycles)}")
        for cycle in report.cycles[:20]:
            print(f"  ! {' -> '.join(cycle)}")
        print(f"\nOrphan components (no dependency edges): {len(report.orphans)}")
        for name in report.orphans[:20]:
            print(f"  - {name}")
        if len(report.orphans) > 20:
            print(f"  ... and {len(report.orphans) - 20} more")
        print(f"\nComponents with undefined dependencies: {len(report.undefined_references)}")
        for name, gaps in list(report.undefined_references.items())[:20]:
            print(f"  - {name} -> {', '.join(gaps)}")
        print(f"\nUndefined flow stages: {len(report.undefined_flow_stages)}")
        for stage in report.undefined_flow_stages[:20]:
            print(f"  - {stage}")

    if args.strict and report.has_blocking_issues:
        print("\nBlocking issues found (cycles).", file=sys.stderr)
        return 1
    return 0


def _cmd_export(args: argparse.Namespace) -> int:
    spec = _load_spec(args.input)
    if args.format == "agents-md":
        text = to_agents_md(spec, title=args.title)
    elif args.format == "markdown":
        text = to_markdown(spec, title=args.title)
    elif args.format == "mermaid":
        text = to_mermaid(spec, source=args.graph, max_edges=args.max_edges)
    else:  # pragma: no cover - argparse restricts choices
        print(f"unknown format {args.format!r}", file=sys.stderr)
        return 1

    if args.output:
        with open(args.output, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
        print(f"Wrote {args.format} to {args.output}")
    else:
        print(text)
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

    if args.dag:
        try:
            dag_report = orch.run_dag()
        except CycleError as exc:
            print(f"Cannot run DAG: {exc}", file=sys.stderr)
            return 1
        print(dag_report.summary)
        for stage in dag_report.stages:
            marker = {"passed": "ok", "failed": "XX", "skipped": "--"}[stage.status]
            detail = f"  ({stage.skipped_reason})" if stage.skipped_reason else ""
            print(f"  [{marker}] {stage.component_name} x{stage.attempts}{detail}")
        return 0 if dag_report.passed else 2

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

    p_lint = sub.add_parser("lint", help="Analyze a spec: cycles, orphans, undefined refs, stats.")
    p_lint.add_argument("input", help="Path to notes (.txt) or an existing spec (.json).")
    p_lint.add_argument("--json", action="store_true", help="Emit the report as JSON.")
    p_lint.add_argument(
        "--strict", action="store_true", help="Exit non-zero if blocking issues (cycles) exist."
    )
    p_lint.set_defaults(func=_cmd_lint)

    p_export = sub.add_parser("export", help="Export the spec for agents/humans.")
    p_export.add_argument("input", help="Path to notes (.txt) or an existing spec (.json).")
    p_export.add_argument(
        "-f",
        "--format",
        choices=["agents-md", "markdown", "mermaid"],
        default="agents-md",
        help="Output format (default: agents-md).",
    )
    p_export.add_argument("-o", "--output", help="Write to this path instead of stdout.")
    p_export.add_argument("--title", default="Project", help="Document title.")
    p_export.add_argument(
        "--graph",
        choices=["flows", "deps"],
        default="flows",
        help="For mermaid: draw flow edges or the depends_on graph.",
    )
    p_export.add_argument(
        "--max-edges", type=int, default=400, help="For mermaid: cap edges (default 400)."
    )
    p_export.set_defaults(func=_cmd_export)

    p_run = sub.add_parser("run", help="Run agents over flows with verification gates.")
    p_run.add_argument("input", help="Path to notes (.txt) or an existing spec (.json).")
    p_run.add_argument("--flow", help="Name of a single flow to run (e.g. flow_001).")
    p_run.add_argument("--all", action="store_true", help="Run every flow.")
    p_run.add_argument(
        "--dag",
        action="store_true",
        help="Build every component once in dependency (topological) order.",
    )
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
