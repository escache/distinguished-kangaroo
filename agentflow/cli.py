"""Command-line interface for agentflow.

Examples:
    python -m agentflow parse specs/life_framework.txt -o spec.toml
    python -m agentflow list specs/life_framework.txt
    python -m agentflow run specs/life_framework.txt --flow flow_001
    python -m agentflow harness spec.toml --dag
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .agent import DagPlanner, FlowPlanner, HarnessAgent, LLMPlanner
from .agents import EchoAgent, Verifier
from .analysis import CycleError, lint
from .config import Config, bootstrap, load_config
from .context import RunContext
from .dashboard import render_html, serve, write_html
from .exporters import to_agents_md, to_markdown, to_mermaid
from .harness import Harness, HarnessReport
from .llm import ChatClient, LLMConfig, LLMError, chat_completer
from .nsv import NSVDefinitions
from .orchestrator import Orchestrator
from .parser import parse_file
from .reports import run_to_json, run_to_markdown
from .runbook import is_remote_source, load as load_runbook
from .runner import RunbookRunner
from .runstore import RunStore
from .scaffold import write_package
from .admin.executor import AdminContext, execute
from .admin.registry import action_catalog, domains, list_actions
from .spec_loader import load_spec as _load_spec
from .verbosity import (
    effective_verbosity,
    print_action_outcomes,
    print_runbook_header,
    verbosity_parent,
)


def _cmd_parse(args: argparse.Namespace) -> int:
    if args.input.endswith(".af"):
        spec = _load_spec(args.input)
    elif args.input.endswith(".toml"):
        spec = _load_spec(args.input)
    else:
        spec = parse_file(args.input)
    payload = spec.to_toml()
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


def _mask_secret(value: str) -> str:
    if not value:
        return "(not set)"
    if len(value) <= 8:
        return "***"
    return f"{value[:4]}...{value[-4:]}"


def _cmd_env(args: argparse.Namespace) -> int:
    cfg: Config = args.config
    keys = args.keys or [
        "SLACK_WEBHOOK_URL",
        "HEALTH_CHECK_URL",
        "AGENTFLOW_LLM_BASE_URL",
        "AGENTFLOW_LLM_MODEL",
        "AGENTFLOW_LLM_API_KEY",
        "AGENTFLOW_STORE",
        "AGENTFLOW_DASHBOARD_HOST",
        "AGENTFLOW_DASHBOARD_PORT",
    ]
    dotenv_path = Path(cfg.project_root) / ".env"
    suggested_health = f"http://127.0.0.1:{cfg.dashboard_port}/api/runs"
    print(f"project root  {cfg.project_root}")
    print(f".env file    {'found' if dotenv_path.is_file() else 'missing'} ({dotenv_path})")
    if cfg.config_path:
        print(f"config        {cfg.config_path}")
    print()
    for key in keys:
        value = os.environ.get(key, "")
        default = cfg.env_defaults.get(key)
        source = "environment"
        if not value and default:
            value = default
            source = "agentflow.toml [env]"
        elif not value:
            source = "unset"
        secretish = key.endswith("_URL") or "WEBHOOK" in key or "API_KEY" in key or "TOKEN" in key
        masked = _mask_secret(value) if secretish else (value or "(not set)")
        extra = ""
        if key == "HEALTH_CHECK_URL" and not os.environ.get(key) and not default:
            extra = f"  (suggested: {suggested_health} when dashboard is running)"
        elif default and key not in os.environ:
            extra = f"  (default in config: {_mask_secret(default)})"
        print(f"  {key:<28} {masked:<24} [{source}]{extra}")
    return 0


def _cmd_welcome(args: argparse.Namespace) -> int:
    """First-run tour for new users — hello.af → deploy → fail → ledger."""
    cfg: Config = args.config
    verbosity = effective_verbosity(args, base=1)
    root = Path(__file__).resolve().parents[1]
    examples = root / "examples"
    hello = examples / "hello.af"
    deploy = examples / "deploy.af"
    deploy_fail = examples / "deploy_fail.af"

    if not hello.is_file():
        print(f"Missing {hello}", file=sys.stderr)
        return 1

    print("=" * 60)
    print("  Welcome to AgentFlow")
    print("  Governance-first verified execution for autonomous systems")
    print("=" * 60)
    print()
    print("New here? Read docs/NEW_USER.md for the full guide.")
    print()

    cfg.ensure_dirs()
    store_path = cfg.store_abs()
    store = RunStore(store_path)
    policy = _load_policy(cfg)

    def _run_af(label: str, path: Path, *, expect_pass: bool = True, quiet: bool = False) -> str | None:
        from .af_compile import compile_file
        from .runner import HarnessRunner

        if not quiet:
            print(f"── {label} ──")
            print(f"  $ python3 -m agentflow harness {path.relative_to(root)}")
        bundle = compile_file(str(path))
        harness = Harness(
            bundle.spec,
            registry=bundle.registry,
            guard=bundle.guard,
            policy=policy,
            stop_on_failure=True,
        )
        runner = HarnessRunner(store=store, policy=policy)
        record = runner.run_flow(
            harness,
            bundle.spec.flows[0].name,
            run_type="af",
            source=str(path),
        )
        print(f"  {record.summary}")
        if verbosity >= 1:
            print_action_outcomes(record.outcomes, verbosity=verbosity)
        ok = record.passed if expect_pass else not record.passed
        if not ok:
            print(f"  unexpected result for {path.name}", file=sys.stderr)
            store.close()
            return None
        print()
        return record.run_id

    # 1. Hello
    run_id = _run_af("1/5  Hello world (your first .af program)", hello)
    if not run_id:
        return 1

    # 2. Typecheck
    print("── 2/5  Compile-time typecheck ──")
    print("  $ python3 -m agentflow typecheck examples/deploy.af")
    from .af_parser import parse_file as parse_af
    from .af_typecheck import typecheck_program

    program = parse_af(str(deploy))
    errors = typecheck_program(program)
    if errors:
        for err in errors:
            print(f"  ! {err}", file=sys.stderr)
        store.close()
        return 1
    print("  ok: examples/deploy.af")
    print()

    # 3. Deploy
    run_id = _run_af("3/5  Governed deploy pipeline (6 stages)", deploy)
    if not run_id:
        return 1

    # 4. Intentional failure
    print("── 4/5  Gate failure demo (expected) ──")
    print("  $ python3 -m agentflow harness examples/deploy_fail.af")
    _run_af("", deploy_fail, expect_pass=False, quiet=True)

    # 5. Ledger
    print("── 5/5  Audit ledger ──")
    print(f"  store: {store_path}")
    integrity = store.verify_chain(run_id)
    if integrity and integrity.get("ok"):
        print(f"  VERIFIED run {run_id} ({integrity['steps']} steps)")
        print(f"  chain head: {integrity['head'][:16]}…")
    else:
        print(f"  run {run_id} recorded (verify manually with --verify)")

    html_path = cfg.dashboard_html_abs()
    write_html(store, html_path, title=cfg.dashboard_title)
    stats = store.stats()
    store.close()

    print()
    print("=" * 60)
    print("  You're set up.")
    print("=" * 60)
    print(f"  runs in store : {stats.get('total_runs', 0)}")
    print(f"  dashboard     : {html_path}")
    print()
    print("Next steps:")
    print("  docs/NEW_USER.md          full new-user guide")
    print("  docs/LANGUAGE.md          .af language reference")
    print("  bash examples/governance_demo.sh   compliance walkthrough")
    print(f"  python3 -m agentflow runs --id {run_id} --verify")
    print(f"  python3 -m agentflow dashboard --serve   # http://127.0.0.1:{cfg.dashboard_port}")
    print()
    return 0


def _cmd_setup(args: argparse.Namespace) -> int:
    cfg: Config = args.config
    verbosity = effective_verbosity(args, base=1)
    cfg.ensure_dirs()
    store_path = cfg.store_abs()
    store = RunStore(store_path)
    runner = RunbookRunner(store=store)

    if cfg.seed_on_setup and cfg.runbooks:
        print(f"Seeding runbooks from {cfg.config_path or 'defaults'}...")
        for name, rel_path in cfg.runbooks.items():
            path = cfg.resolve(rel_path)
            runbook = load_runbook(path)
            problems = runbook.validate()
            if problems:
                print(f"  skip {name}: invalid runbook ({problems[0]})", file=sys.stderr)
                continue
            record = runner.run(runbook, goal=f"setup:{name}")
            if verbosity <= 0:
                print(f"  [{record.status}] {name} -> {record.run_id}")
            else:
                print(f"  [{record.status}] {name} -> {record.run_id}  ({record.summary.split(':', 1)[-1].strip()})")
                if verbosity >= 2:
                    steps_by_id = {s.id: s for s in runbook.steps}
                    stored = store.get_run(record.run_id)
                    print_action_outcomes(
                        record.outcomes,
                        steps_by_id=steps_by_id,
                        stored_steps=stored.get("steps", []) if stored else None,
                        verbosity=verbosity - 1,
                    )

    html_path = cfg.dashboard_html_abs()
    write_html(store, html_path, title=cfg.dashboard_title)
    stats = store.stats()
    store.close()

    print()
    print("agentflow is configured.")
    if cfg.config_path:
        print(f"  config     {cfg.config_path}")
    print(f"  store      {store_path}")
    print(f"  dashboard  {html_path}")
    print(f"  runs       {stats.get('total_runs', 0)} in store")
    print()
    print("Next:")
    print(
        f"  python -m agentflow dashboard --serve   "
        f"# live at http://127.0.0.1:{cfg.dashboard_port}"
    )
    print(f"  open {html_path}                        # static preview")
    if cfg.runbooks:
        example = next(iter(cfg.runbooks.values()))
        print(f"  python -m agentflow runbook {example}")
    return 0


def _cmd_scaffold(args: argparse.Namespace) -> int:
    spec = _load_spec(args.input)
    summary = write_package(spec, args.output, package_name=args.package)
    print(
        f"Generated {summary['processes']} process functions "
        f"({summary['actions']} action names) across {summary['modules']} modules."
    )
    print(f"Package: {summary['package']}")
    print(f"Files written: {len(summary['files'])}")
    return 0


def _cmd_characterize(args: argparse.Namespace) -> int:
    from .characterization import run_characterization_cli

    if args.dry_run and args.write:
        print("Use only one of --dry-run or --write", file=sys.stderr)
        return 1
    write = bool(args.write)
    return run_characterization_cli(
        args.paths,
        write=write,
        json_output=args.json,
        policy_path=args.policy,
        registry_path=args.registry,
        transcript_path=args.transcript,
    )


def _load_policy(cfg: Config | None):
    if cfg is None or not cfg.policy_path:
        return None
    from .policy import load_policy

    return load_policy(cfg.resolve(cfg.policy_path))


def _cmd_harness(args: argparse.Namespace) -> int:
    verbosity = effective_verbosity(args, base=1)
    cfg: Config | None = getattr(args, "config", None)
    policy = _load_policy(cfg)
    if args.input.endswith(".af"):
        from .af_compile import compile_file

        bundle = compile_file(args.input)
    else:
        from .spec_loader import load_bundle

        bundle = load_bundle(args.input)
    harness = Harness(
        bundle.spec,
        registry=bundle.registry,
        guard=bundle.guard,
        policy=policy,
        max_attempts=args.max_attempts,
        stop_on_failure=not args.keep_going,
    )
    ctx = RunContext()
    flow_params: dict[str, str] = {}
    for pair in getattr(args, "param", []) or []:
        if "=" not in pair:
            print(f"invalid --param {pair!r}, expected key=value", file=sys.stderr)
            return 1
        key, value = pair.split("=", 1)
        flow_params[key] = value
    persist = (
        cfg is not None
        and cfg.persist_harness
        and not getattr(args, "no_persist", False)
    )
    run_type = "af" if args.input.endswith(".af") else "harness"
    source_text = ""
    if persist:
        try:
            with open(args.input, "r", encoding="utf-8") as handle:
                source_text = handle.read()
        except OSError:
            source_text = args.input

    report: HarnessReport | None = None
    if persist and cfg is not None:
        from .runner import HarnessRunner

        runner = HarnessRunner(
            store=RunStore(cfg.store_abs()),
            max_attempts=args.max_attempts,
            stop_on_failure=not args.keep_going,
            policy=policy,
        )
        if args.dag:
            try:
                report = harness.run_dag(ctx)
            except CycleError as exc:
                print(f"Cannot run DAG: {exc}", file=sys.stderr)
                return 1
            record = runner.run_report(
                harness,
                report,
                name="dag",
                run_type=run_type,
                source=source_text,
                ctx=ctx,
            )
        else:
            flow_name = args.flow or (bundle.spec.flows[0].name if bundle.spec.flows else "")
            if not flow_name:
                print("No flows found in spec.", file=sys.stderr)
                return 1
            record = runner.run_flow(
                harness,
                flow_name,
                run_type=run_type,
                source=source_text,
                source_path=args.input,
                ctx=ctx,
                params=flow_params or None,
            )
            report = HarnessReport(name=flow_name, outcomes=record.outcomes)
        print(record.summary)
        print(f"  persisted: {cfg.store_abs()} (run_id={record.run_id})")
    elif args.dag:
        try:
            report = harness.run_dag(ctx)
        except CycleError as exc:
            print(f"Cannot run DAG: {exc}", file=sys.stderr)
            return 1
    elif args.flow:
        report = harness.run_flow(args.flow, ctx, params=flow_params or None)
    else:
        if not bundle.spec.flows:
            print("No flows found in spec.", file=sys.stderr)
            return 1
        report = harness.run_flow(bundle.spec.flows[0], ctx, params=flow_params or None)

    assert report is not None
    if not persist:
        print(report.summary)
    print_action_outcomes(report.outcomes, verbosity=verbosity)
    if args.trace or verbosity >= 2:
        print("\n--- trace ---")
        print(harness.tracer.timeline())
    if persist and cfg is not None and record.status == "pending_approval":
        print(f"  awaiting approval: run_id={record.run_id}", file=sys.stderr)
        return 3
    if report.pending:
        return 3
    return 0 if report.passed else 2


def _cmd_life_compile(args: argparse.Namespace) -> int:
    from .life_map import compile_map_file, parse_map_text

    path = Path(args.input)
    system = parse_map_text(path.read_text(encoding="utf-8"), source=str(path))
    text = compile_map_file(path, output=args.output)
    if args.output:
        print(
            f"Wrote {args.output} "
            f"({len(system.entries)} components, {len(system.flows)} flows, "
            f"{len(system.sections)} sections)"
        )
    else:
        print(text)
    return 0


def _cmd_life_run(args: argparse.Namespace) -> int:
    from .af_compile import compile_file
    from .context import RunContext
    from .harness import Harness
    from .life_map import compile_map_file

    path = Path(args.input)
    if path.suffix == ".map":
        af_path = args.af_output or path.with_suffix(".af")
        compile_map_file(path, output=af_path)
        source = str(af_path)
    else:
        source = str(path)

    bundle = compile_file(source)
    flow_name = args.flow
    if not flow_name:
        if not bundle.spec.flows:
            print("no flows in spec", file=sys.stderr)
            return 1
        flow_name = bundle.spec.flows[0].name
    report = Harness(bundle.spec, registry=bundle.registry, guard=bundle.guard).run_flow(
        flow_name, RunContext()
    )
    print(report.summary)
    if args.report:
        Path(args.report).write_text(
            json.dumps(report.to_dict(), indent=2) + "\n", encoding="utf-8"
        )
    return 0 if report.passed else 2


def _cmd_graph_validate(args: argparse.Namespace) -> int:
    from .graph_parser import parse_graph_file

    graph = parse_graph_file(args.input)
    order = graph.ordered_nodes()
    print(
        f"valid graph: {len(graph.nodes)} nodes, {len(graph.edges)} typed edges, "
        f"{len(graph.policies)} policies, execution order: {' -> '.join(order)}"
    )
    return 0


def _cmd_graph_run(args: argparse.Namespace) -> int:
    from .graph_compile import GraphExecutor, compile_graph, compile_system
    from .graph_parser import parse_graph_file, parse_system_file

    path = Path(args.input)
    try:
        system = parse_system_file(path)
        bundle = compile_system(system, flow_name=args.flow or "execution_graph")
    except Exception:
        graph = parse_graph_file(path)
        bundle = compile_graph(graph, flow_name=args.flow or "execution_graph")
    result = GraphExecutor(bundle).run()
    print(result["summary"])
    if args.report:
        Path(args.report).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if args.verbose:
        for event in result["events"]:
            print(f"  {event['kind']}: {event.get('action', '')} {event.get('detail', '')}")
    return 0 if result["passed"] else 2


def _cmd_typecheck(args: argparse.Namespace) -> int:
    from .af_parser import parse_file, parse_text
    from .af_typecheck import typecheck_program

    path = args.input
    if path.endswith(".af") and Path(path).is_file():
        program = parse_file(path)
    else:
        with open(path, "r", encoding="utf-8") as handle:
            program = parse_text(handle.read(), source=path)
    errors = typecheck_program(program, flow_name=args.flow or None)
    if errors:
        for err in errors:
            print(str(err), file=sys.stderr)
        return 1
    print(f"ok: {path}")
    return 0


def _cmd_emit(args: argparse.Namespace) -> int:
    from .af_emit import EmitRequest, emit_with_repair

    req = EmitRequest(
        goal=args.goal,
        stages=args.stage,
        flow_name=args.flow,
        param_name=args.param_name or "",
        param_type=args.param_type,
        param_default=args.param_default or "",
    )
    src, notes = emit_with_repair(req, source=args.output or "emitted.af")
    if args.output:
        Path(args.output).write_text(src, encoding="utf-8")
        print(f"Wrote {args.output}")
    else:
        print(src, end="")
    for note in notes:
        print(f"# emit: {note}", file=sys.stderr)
    return 0


def _cmd_resume(args: argparse.Namespace) -> int:
    from .af_compile import compile_file
    from .runner import HarnessRunner
    from .spec_loader import load_bundle

    cfg: Config = args.config
    store = RunStore(args.store)
    checkpoint = store.get_checkpoint(args.run_id)
    if checkpoint is None:
        print(f"No checkpoint for run {args.run_id!r}", file=sys.stderr)
        store.close()
        return 1
    source = checkpoint.get("source") or ""
    source_path = Path(source)
    if not source_path.is_file() and source:
        alt = Path.cwd() / source
        if alt.is_file():
            source_path = alt
    if source_path.suffix == ".af" and source_path.is_file():
        bundle = compile_file(str(source_path))
    elif source.endswith(".toml") and Path(source).is_file():
        bundle = load_bundle(source)
    else:
        print("Cannot resume: checkpoint source is missing or unsupported", file=sys.stderr)
        store.close()
        return 1
    policy = _load_policy(cfg)
    harness = Harness(
        bundle.spec,
        registry=bundle.registry,
        guard=bundle.guard,
        policy=policy,
        max_attempts=args.max_attempts,
        stop_on_failure=not args.keep_going,
    )
    runner = HarnessRunner(
        store=store,
        max_attempts=args.max_attempts,
        stop_on_failure=not args.keep_going,
        policy=policy,
    )
    record = runner.resume_flow(harness, args.run_id, approved_by=args.by)
    print(record.summary)
    store.close()
    if record.status == "pending_approval":
        return 3
    return 0 if record.passed else 2


def _cmd_anchor(args: argparse.Namespace) -> int:
    from .anchor import anchor_run_chain

    store = RunStore(args.store)
    try:
        record = anchor_run_chain(store, args.run_id, args.dest)
    finally:
        store.close()
    if args.json:
        print(json.dumps(record, indent=2))
    else:
        print(f"anchored run {args.run_id} -> {record.get('anchor_dest')}")
        print(f"  chain_head: {record.get('chain_head')}")
    return 0 if record.get("ok") else 1


def _cmd_llm(args: argparse.Namespace) -> int:
    """Talk to the configured OpenAI-compatible model endpoint."""
    cfg = LLMConfig.from_env(
        base_url=args.base_url,
        model=args.model,
        timeout=args.timeout,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
    )
    client = ChatClient(cfg)
    if args.list_models:
        try:
            for name in client.models():
                print(name)
        except LLMError as exc:
            print(f"LLM request failed: {exc}", file=sys.stderr)
            return 1
        return 0
    if args.check:
        print(f"endpoint  {cfg.api_base}")
        print(f"model     {cfg.model}")
        print(f"token     {'set' if cfg.api_key else 'not set'}")
    prompt = args.prompt
    if prompt == "-" or (prompt is None and not sys.stdin.isatty()):
        prompt = sys.stdin.read().strip()
    if args.check and not prompt:
        prompt = "Reply with the single word: ok"
    if not prompt:
        print("Provide a prompt (positional, '-' for stdin) or use --check.", file=sys.stderr)
        return 1

    try:
        reply = client.complete(prompt, system=args.system)
    except LLMError as exc:
        print(f"LLM request failed: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps({"model": cfg.model, "prompt": prompt, "response": reply}, indent=2))
    else:
        print(reply)
    return 0


def _cmd_agent(args: argparse.Namespace) -> int:
    spec = _load_spec(args.input)
    verbosity = effective_verbosity(args, base=1)
    harness = Harness(
        spec,
        max_attempts=args.max_attempts,
        stop_on_failure=not args.keep_going,
    )
    if args.planner == "dag":
        planner = DagPlanner()
    elif args.planner == "llm":
        cfg = LLMConfig.from_env(base_url=args.llm_base_url, model=args.llm_model)
        if verbosity >= 1:
            print(f"LLM planner: {cfg.describe()}")
        planner = LLMPlanner(chat_completer(cfg))
    else:
        planner = FlowPlanner()
    agent = HarnessAgent(harness, planner=planner, max_replans=args.max_replans)

    try:
        report = agent.achieve(args.goal)
    except CycleError as exc:
        print(f"Planning failed: {exc}", file=sys.stderr)
        return 1

    print(f"Goal: {args.goal}")
    print(f"Plan: {' -> '.join(report.plan) or '(empty)'}")
    print(report.summary)
    print_action_outcomes(report.outcomes, verbosity=verbosity)
    if args.trace or verbosity >= 2:
        print("\n--- trace ---")
        print(harness.tracer.timeline())
    return 0 if report.achieved else 2


def _live_runbook_url(cfg: Config, name: str) -> str:
    host = os.environ.get("AGENTFLOW_LIVE_HOST", "127.0.0.1")
    return f"http://{host}:{cfg.dashboard_port}/api/runbooks/{name}"


def _resolve_runbook_source(args: argparse.Namespace, cfg: Config) -> tuple[str, str]:
    """Return ``(load_source, display_source)`` for a runbook command."""
    chosen = sum(1 for value in (args.live, args.name, args.input) if value)
    if chosen > 1:
        raise ValueError("Use only one of: path/URL argument, --name, or --live")
    if args.live:
        if args.live not in cfg.runbooks:
            known = ", ".join(cfg.runbooks) or "(none configured)"
            raise ValueError(f"Unknown live runbook {args.live!r}. Configured: {known}")
        url = _live_runbook_url(cfg, args.live)
        return url, url
    if args.name:
        if args.name not in cfg.runbooks:
            known = ", ".join(cfg.runbooks) or "(none configured)"
            raise ValueError(f"Unknown runbook {args.name!r}. Configured: {known}")
        path = cfg.resolve(cfg.runbooks[args.name])
        return path, path
    if args.input:
        return args.input, args.input
    raise ValueError("Provide a runbook path/URL, --name, or --live from agentflow.toml")


def _cmd_runbook(args: argparse.Namespace) -> int:
    cfg: Config = args.config
    try:
        load_source, display_source = _resolve_runbook_source(args, cfg)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    try:
        runbook = load_runbook(load_source)
    except (OSError, ValueError) as exc:
        print(f"Failed to load runbook from {display_source}: {exc}", file=sys.stderr)
        return 1
    problems = runbook.validate()
    if problems:
        print("Invalid runbook:", file=sys.stderr)
        for problem in problems:
            print(f"  - {problem}", file=sys.stderr)
        return 1
    if args.validate_only:
        print(f"OK: {runbook.name} ({len(runbook.steps)} steps)")
        return 0

    verbosity = effective_verbosity(args, base=1)
    print_runbook_header(
        runbook.name,
        goal=args.goal or "",
        step_count=len(runbook.steps),
        store_path=args.store,
        input_path=display_source,
        verbosity=verbosity,
    )

    store = RunStore(args.store)
    runner = RunbookRunner(
        store=store,
        max_attempts=args.max_attempts,
        stop_on_failure=not args.keep_going,
    )
    record = runner.run(runbook, goal=args.goal or "")
    stored = store.get_run(record.run_id)
    print(record.summary)
    print_action_outcomes(
        record.outcomes,
        steps_by_id={s.id: s for s in runbook.steps},
        stored_steps=stored.get("steps", []) if stored else None,
        verbosity=verbosity,
    )
    print(f"\nPersisted to {args.store} as run {record.run_id}")

    if args.export:
        run = store.get_run(record.run_id)
        if run:
            export_path = Path(args.export)
            export_path.parent.mkdir(parents=True, exist_ok=True)
            if str(export_path).endswith(".json"):
                text = run_to_json(run)
            else:
                text = run_to_markdown(run)
            with open(export_path, "w", encoding="utf-8") as handle:
                handle.write(text + "\n")
            print(f"Wrote audit report to {export_path}")

    if args.refresh_dashboard:
        html_path = cfg.dashboard_html_abs()
        write_html(store, html_path, title=cfg.dashboard_title)
        print(f"Refreshed dashboard: {html_path}")

    store.close()
    return 0 if record.passed else 2


def _cmd_runs(args: argparse.Namespace) -> int:
    store = RunStore(args.store)
    try:
        if args.export and args.id:
            run = store.get_run(args.id)
            if not run:
                print(f"No run {args.id!r} in {args.store}", file=sys.stderr)
                return 1
            export_path = Path(args.export)
            export_path.parent.mkdir(parents=True, exist_ok=True)
            if getattr(args, "bundle", False) or str(export_path).endswith(".zip"):
                from .evidence import export_evidence_bundle

                cfg: Config | None = getattr(args, "config", None)
                policy_doc = None
                if cfg and cfg.policy_path:
                    from .policy import load_policy

                    policy_doc = load_policy(cfg.resolve(cfg.policy_path)).to_dict()
                path = export_evidence_bundle(
                    run,
                    export_path,
                    policy=policy_doc,
                    policy_decisions=run.get("policy_decisions"),
                )
                print(f"Wrote evidence bundle to {path}")
                return 0
            text = run_to_json(run) if str(export_path).endswith(".json") else run_to_markdown(run)
            with open(export_path, "w", encoding="utf-8") as handle:
                handle.write(text + "\n")
            print(f"Wrote audit report to {export_path}")
            return 0
        if args.verify and args.id:
            result = store.verify_chain(args.id)
            if result is None:
                print(f"No run {args.id!r} in {args.store}", file=sys.stderr)
                return 1
            if args.json:
                print(json.dumps(result, indent=2))
            elif result["ok"]:
                print(f"VERIFIED  run {args.id}  ({result['steps']} steps)")
                print(f"  sealed head: {result['head']}")
            else:
                print(f"TAMPERED  run {args.id}: {result['reason']}", file=sys.stderr)
                if result["broken_at"] is not None:
                    print(f"  first broken step: seq {result['broken_at']}", file=sys.stderr)
            return 0 if result["ok"] else 1
        if args.id:
            run = store.get_run(args.id)
            if not run:
                print(f"No run {args.id!r} in {args.store}", file=sys.stderr)
                return 1
            if args.json:
                print(json.dumps(run, indent=2))
                return 0
            dur = run.get("duration_s")
            print(f"Run {run['id']}  runbook={run['runbook']}  status={run['status']}", end="")
            print(f"  duration={dur}s" if dur is not None else "")
            integrity = run.get("integrity") or {}
            if integrity:
                verdict = "VERIFIED" if integrity.get("ok") else f"TAMPERED ({integrity.get('reason')})"
                print(f"Integrity: {verdict}")
            if run.get("goal"):
                print(f"Goal: {run['goal']}")
            for step in run.get("steps", []):
                print(f"  [{step['status']}] {step['action']} ({step.get('type')}) x{step['attempts']}", end="")
                print(f"  err={step['error']}" if step.get("error") else "")
        elif args.stats:
            print(json.dumps(store.stats(), indent=2))
        else:
            runs = store.list_runs(status=args.status, limit=args.limit)
            if not runs:
                print("No runs recorded.")
            for run in runs:
                dur = run.get("duration_s")
                dur_s = f"{dur}s" if dur is not None else "-"
                print(f"{run['id']}  {run['status']:<8}  {run['runbook']:<24}  {dur_s}")
    finally:
        store.close()
    return 0


def _cmd_admin(args: argparse.Namespace) -> int:
    from .admin import handlers as _handlers  # noqa: F401

    cfg: Config = args.config
    ctx = AdminContext(config=cfg, store_path=args.store)

    if args.admin_command == "list":
        items = list_actions(domain=args.domain)
        if args.json:
            print(json.dumps(action_catalog(), indent=2))
            return 0
        print(f"# {len(items)} admin actions\n")
        current = ""
        for item in items:
            if item.domain != current:
                current = item.domain
                print(f"\n## {current}")
            req = ", ".join(p.name for p in item.params if p.required) or "—"
            print(f"  {item.id:<22} {item.description}")
            print(f"    params: {req}")
        return 0

    if args.admin_command == "domains":
        print("\n".join(domains()))
        return 0

    # run
    params: dict = {}
    if args.params:
        params.update(json.loads(args.params))
    for pair in args.param or []:
        if "=" not in pair:
            print(f"invalid --param {pair!r}, expected key=value", file=sys.stderr)
            return 1
        key, value = pair.split("=", 1)
        params[key] = value

    result = execute(ctx, args.action, params)
    if args.json:
        print(json.dumps(result.to_dict(), indent=2))
    else:
        print(f"[{'ok' if result.ok else 'XX'}] {result.action} ({result.duration_s}s)")
        if result.error:
            print(f"  error: {result.error}", file=sys.stderr)
        if result.output is not None:
            if isinstance(result.output, (dict, list)):
                print(json.dumps(result.output, indent=2))
            else:
                print(result.output)
    return result.exit_code


def _cmd_dashboard(args: argparse.Namespace) -> int:
    cfg: Config = getattr(args, "config", None)
    if args.serve:
        httpd = serve(
            args.store,
            host=args.host,
            port=args.port,
            title=args.title,
            runbooks=cfg.runbooks if cfg else None,
            resolve_runbook=cfg.resolve if cfg else None,
            config=cfg,
            admin_title=f"{cfg.dashboard_title} — Admin" if cfg else "agentflow admin",
        )
        local = f"http://127.0.0.1:{args.port}"
        print(f"Serving dashboard for {args.store}")
        print(f"  local   {local}")
        print(f"  admin   {local}/admin")
        print(f"  api     {local}/api/runs")
        print(f"  actions {local}/api/admin/actions")
        if cfg and cfg.runbooks:
            print(f"  runbooks {local}/api/runbooks")
            for name in sorted(cfg.runbooks):
                print(f"           {local}/api/runbooks/{name}")
        if args.host == "0.0.0.0":
            print("  tip     forward this port in Cursor Ports if you're remote")
        print("  (Ctrl-C to stop)")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nStopped.")
        finally:
            httpd.server_close()
        return 0

    store = RunStore(args.store)
    try:
        output = args.output
        if not output and hasattr(args, "config"):
            output = args.config.dashboard_html_abs()
        if output:
            write_html(store, output, title=args.title)
            print(f"Wrote dashboard to {output}")
        else:
            print(render_html(store, title=args.title))
    finally:
        store.close()
    return 0


def _cmd_run(args: argparse.Namespace) -> int:
    spec = _load_spec(args.input)
    verbosity = effective_verbosity(args, base=1)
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
            line = f"  [{marker}] {stage.component_name} x{stage.attempts}{detail}"
            if verbosity >= 1 and stage.outcome and stage.outcome.notes:
                line += f"  ({stage.outcome.notes})"
            print(line)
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
            line = f"  [{marker}] {stage.component_name} x{stage.attempts}{detail}"
            if verbosity >= 1 and stage.outcome and stage.passed and stage.outcome.notes:
                line += f"  ({stage.outcome.notes})"
            print(line)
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


def _cmd_nsv(args: argparse.Namespace) -> int:
    command = args.nsv_command

    # `derive` reads a SPEC (notes/.toml), not an NSV definitions file.
    if command == "derive":
        spec = _load_spec(args.input)
        defs = NSVDefinitions.from_spec(spec)
        payload = defs.to_toml()
        if args.output:
            with open(args.output, "w", encoding="utf-8") as handle:
                handle.write(payload)
            print(
                f"Derived {len(defs.primitives)} primitives and {len(defs.compounds)} "
                f"composites from {args.input} -> {args.output}"
            )
        else:
            print(payload)
        problems = defs.validate()
        if problems:
            print(f"  warning: {len(problems)} validation issue(s)", file=sys.stderr)
            for problem in problems[:10]:
                print(f"    - {problem}", file=sys.stderr)
        return 0

    try:
        defs = NSVDefinitions.load(args.input)
    except (OSError, ValueError) as exc:
        print(f"Failed to load NSV definitions from {args.input}: {exc}", file=sys.stderr)
        return 1

    if command == "list":
        print(f"# {len(defs.primitives)} primitives, {len(defs.compounds)} compounds\n")
        print("## Primitives")
        for prim in defs.primitives.values():
            print(f"  {prim.name:14s} [{prim.in_type} -> {prim.out_type}]  {prim.responsibility}")
        print("\n## Compounds")
        for name in sorted(defs.compounds):
            in_t, out_t = defs.ports_of(name)
            print(f"  {name:28s} [{in_t} -> {out_t}]  = {' -> '.join(defs.decompose(name))}")
        return 0

    if command == "validate":
        problems = defs.validate()
        if problems:
            print("Invalid NSV definitions:", file=sys.stderr)
            for problem in problems:
                print(f"  - {problem}", file=sys.stderr)
            return 1
        print(f"OK: {len(defs.primitives)} primitives, {len(defs.compounds)} compounds (ports compatible)")
        return 0

    if command == "show":
        name = args.name
        if name not in defs.primitives and name not in defs.compounds:
            print(f"Unknown NSV {name!r}", file=sys.stderr)
            return 1
        in_t, out_t = defs.ports_of(name)
        kind = "primitive" if defs.is_primitive(name) else "compound"
        print(f"{name} ({kind}) [{in_t} -> {out_t}]")
        print(f"  decomposition: {' -> '.join(defs.decompose(name))}")
        consumers = defs.compatible_consumers(name)
        if not consumers:
            shown = "none"
        elif len(consumers) > 15:
            shown = f"{', '.join(consumers[:15])} ... (+{len(consumers) - 15} more)"
        else:
            shown = ", ".join(consumers)
        print(f"  accepted by ({len(consumers)} compatible consumers): {shown}")
        return 0

    if command == "export":
        if args.format == "json":
            payload = json.dumps(defs.reference_dict(), indent=2)
        else:
            payload = defs.to_reference_markdown(title=args.title)
        if args.output:
            with open(args.output, "w", encoding="utf-8") as handle:
                handle.write(payload + ("\n" if not payload.endswith("\n") else ""))
            print(
                f"Wrote {len(defs.primitives)} primitives and {len(defs.compounds)} "
                f"composites to {args.output}"
            )
        else:
            print(payload)
        return 0

    if command == "scaffold":
        problems = defs.validate()
        if problems:
            print("Invalid NSV definitions:", file=sys.stderr)
            for problem in problems:
                print(f"  - {problem}", file=sys.stderr)
            return 1
        summary = defs.write_package(args.output, package_name=args.package)
        print(
            f"Wrote {summary['primitives']} primitive + {summary['composites']} composite "
            f"patterns to {summary['package']}"
        )
        for fname in summary["files"]:
            print(f"  - {fname}")
        return 0

    if command == "run":
        name = args.name
        if not defs.is_compound(name) and not defs.is_primitive(name):
            print(f"Unknown NSV {name!r}", file=sys.stderr)
            return 1
        problems = defs.validate()
        if problems:
            print("Invalid NSV definitions:", file=sys.stderr)
            for problem in problems:
                print(f"  - {problem}", file=sys.stderr)
            return 1
        spec = defs.to_spec()
        harness = Harness(spec, registry=defs.build_registry())
        ctx = RunContext()
        if defs.is_compound(name):
            report = harness.run_flow(name, ctx)
        else:
            outcome = harness.run_action(name, ctx)
            report = None
            print(f"[{outcome.status}] {outcome.action}")
        if report is not None:
            print(report.summary)
            for outcome in report.outcomes:
                print(f"  [{outcome.status}] {outcome.action}")
            if args.trace:
                print("\n" + harness.tracer.timeline())
            return 0 if report.passed else 2
        return 0 if outcome.status == "passed" else 2

    print(f"Unknown nsv command {command!r}", file=sys.stderr)
    return 1


def build_parser(cfg: Config | None = None) -> argparse.ArgumentParser:
    cfg = cfg or load_config()
    vflags = verbosity_parent()
    parser = argparse.ArgumentParser(
        prog="agentflow",
        description="Turn architecture notes into agent-ready specs and run a self-verifying agent pipeline.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_setup = sub.add_parser(
        "setup",
        parents=[vflags],
        help="One-time setup: create dirs, seed runbooks, write dashboard (reads agentflow.toml).",
    )
    p_setup.set_defaults(func=_cmd_setup, config=cfg)

    p_welcome = sub.add_parser(
        "welcome",
        parents=[vflags],
        help="First-run tour for new users (hello.af → deploy → ledger).",
    )
    p_welcome.set_defaults(func=_cmd_welcome, config=cfg)

    p_env = sub.add_parser(
        "env",
        help="Show integration env vars (masked). Loads .env and agentflow.toml [env] defaults.",
    )
    p_env.add_argument(
        "keys",
        nargs="*",
        help="Specific keys to show (default: SLACK_WEBHOOK_URL, HEALTH_CHECK_URL, ...).",
    )
    p_env.set_defaults(func=_cmd_env, config=cfg)

    p_parse = sub.add_parser("parse", help="Parse notes/JSON into a structured spec.")
    p_parse.add_argument("input", help="Path to .af, notes (.txt), or spec (.toml).")
    p_parse.add_argument("-o", "--output", help="Write spec JSON here instead of stdout.")
    p_parse.set_defaults(func=_cmd_parse)

    p_list = sub.add_parser("list", help="List components and flows.")
    p_list.add_argument("input", help="Path to notes (.txt) or a parsed spec (.toml).")
    p_list.set_defaults(func=_cmd_list)

    p_lint = sub.add_parser("lint", help="Analyze a spec: cycles, orphans, undefined refs, stats.")
    p_lint.add_argument("input", help="Path to notes (.txt) or a parsed spec (.toml).")
    p_lint.add_argument("--json", action="store_true", help="Emit the report as JSON.")
    p_lint.add_argument(
        "--strict", action="store_true", help="Exit non-zero if blocking issues (cycles) exist."
    )
    p_lint.set_defaults(func=_cmd_lint)

    p_typecheck = sub.add_parser("typecheck", help="Compile-time gate validation for .af programs.")
    p_typecheck.add_argument("input", help="Path to .af source.")
    p_typecheck.add_argument("--flow", help="Typecheck only this flow (default: first).")
    p_typecheck.set_defaults(func=_cmd_typecheck)

    p_life = sub.add_parser("life", help="Life-framework map → .af compile and run.")
    life_sub = p_life.add_subparsers(dest="life_command", required=True)

    p_life_compile = life_sub.add_parser(
        "compile", help="Compile an integrated system .map into directing .af source."
    )
    p_life_compile.add_argument("input", help="Path to integrated system .map file.")
    p_life_compile.add_argument(
        "-o", "--output", help="Write generated .af here (default: stdout)."
    )
    p_life_compile.set_defaults(func=_cmd_life_compile)

    p_life_run = life_sub.add_parser(
        "run", help="Compile a .map (or run a .af) through the harness."
    )
    p_life_run.add_argument("input", help="Path to .map or generated .af.")
    p_life_run.add_argument("--flow", help="Flow name (default: first flow).")
    p_life_run.add_argument(
        "--af-output",
        help="When input is .map, write intermediate .af here (default: same basename .af).",
    )
    p_life_run.add_argument("--report", help="Write JSON harness report to this path.")
    p_life_run.set_defaults(func=_cmd_life_run)

    p_graph = sub.add_parser(
        "graph",
        help="Executable graph specs — knowledge graph → verification relay → harness.",
    )
    graph_sub = p_graph.add_subparsers(dest="graph_command", required=True)

    p_graph_validate = graph_sub.add_parser(
        "validate", help="Parse and validate a .graph.json/.toml/.yaml specification."
    )
    p_graph_validate.add_argument("input", help="Path to graph spec file.")
    p_graph_validate.set_defaults(func=_cmd_graph_validate)

    p_graph_run = graph_sub.add_parser(
        "run", help="Compile and execute an executable graph specification."
    )
    p_graph_run.add_argument("input", help="Path to graph spec file.")
    p_graph_run.add_argument("--flow", help="Flow name (default: execution_graph).")
    p_graph_run.add_argument("--report", help="Write JSON execution report.")
    p_graph_run.add_argument("-v", "--verbose", action="store_true", help="Print node events.")
    p_graph_run.set_defaults(func=_cmd_graph_run)

    p_emit = sub.add_parser("emit", help="Emit a .af program from structured input (with typecheck repair).")
    p_emit.add_argument("--goal", required=True, help="Goal description for emitted components.")
    p_emit.add_argument(
        "--stage",
        action="append",
        default=[],
        help="Flow stage name (repeatable, at least two).",
    )
    p_emit.add_argument("--flow", default="main", help="Flow name (default: main).")
    p_emit.add_argument("--param-name", help="Optional flow parameter name.")
    p_emit.add_argument("--param-type", default="string", help="Flow parameter type.")
    p_emit.add_argument("--param-default", help="Flow parameter default value.")
    p_emit.add_argument("-o", "--output", help="Write emitted .af to this path.")
    p_emit.set_defaults(func=_cmd_emit)

    p_resume = sub.add_parser(
        "resume",
        parents=[vflags],
        help="Resume a harness run paused for human approval.",
    )
    p_resume.add_argument("run_id", help="Run id with a saved checkpoint.")
    p_resume.add_argument("--store", default=cfg.store_abs(), help="SQLite run store.")
    p_resume.add_argument("--by", default="cli", help="Approver identity recorded in the ledger.")
    p_resume.add_argument("--max-attempts", type=int, default=3, help="Retries per action.")
    p_resume.add_argument("--keep-going", action="store_true", help="Continue after an action fails.")
    p_resume.set_defaults(func=_cmd_resume, config=cfg)

    p_anchor = sub.add_parser("anchor", help="Anchor a run's chain head to a file or HTTP endpoint.")
    p_anchor.add_argument("run_id", help="Run id to anchor.")
    p_anchor.add_argument("dest", help="Destination file path or http(s) URL.")
    p_anchor.add_argument("--store", default=cfg.store_abs(), help="SQLite run store.")
    p_anchor.add_argument("--json", action="store_true", help="JSON output.")
    p_anchor.set_defaults(func=_cmd_anchor, config=cfg)

    p_export = sub.add_parser("export", help="Export the spec for agents/humans.")
    p_export.add_argument("input", help="Path to notes (.txt) or a parsed spec (.toml).")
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

    p_scaffold = sub.add_parser(
        "scaffold", help="Generate a process function for every stage/action (editable package)."
    )
    p_scaffold.add_argument("input", help="Path to notes (.txt) or a parsed spec (.toml).")
    p_scaffold.add_argument(
        "-o", "--output", default="generated", help="Output directory (default: generated)."
    )
    p_scaffold.add_argument("--package", default="processes", help="Package name (default: processes).")
    p_scaffold.set_defaults(func=_cmd_scaffold)

    p_characterize = sub.add_parser(
        "characterize",
        help="Assign SPEC-IDs, gather evidence, inject file semantics headers.",
    )
    p_characterize.add_argument(
        "paths",
        nargs="+",
        help="File paths or globs relative to project root (e.g. analyze_*.py).",
    )
    p_characterize.add_argument(
        "--dry-run",
        action="store_true",
        help="Classify without writing headers (default unless --write).",
    )
    p_characterize.add_argument(
        "--write",
        action="store_true",
        help="Write governed header blocks to allowed paths.",
    )
    p_characterize.add_argument(
        "--json",
        action="store_true",
        help="Emit full characterization report as JSON.",
    )
    p_characterize.add_argument(
        "--policy",
        help="Path to characterization policy TOML (default: examples/policies/characterization.toml).",
    )
    p_characterize.add_argument(
        "--registry",
        help="Path to file semantics registry TOML (default: specs/file_semantics_registry.toml).",
    )
    p_characterize.add_argument(
        "--transcript",
        help="Optional conversation transcript path for supplemental evidence.",
    )
    p_characterize.set_defaults(func=_cmd_characterize)

    p_harness = sub.add_parser(
        "harness", parents=[vflags], help="Execute process functions over a flow or the dependency DAG."
    )
    p_harness.add_argument("input", help="Path to .af, notes (.txt), or spec (.toml).")
    p_harness.add_argument("--flow", help="Name of a single flow to run (e.g. flow_001).")
    p_harness.add_argument(
        "--dag", action="store_true", help="Run every component in dependency order."
    )
    p_harness.add_argument("--max-attempts", type=int, default=3, help="Retries per action.")
    p_harness.add_argument(
        "--keep-going", action="store_true", help="Continue after an action fails."
    )
    p_harness.add_argument("--trace", action="store_true", help="Print the run timeline.")
    p_harness.add_argument(
        "--no-persist",
        action="store_true",
        help="Do not write harness/.af runs to the audit store.",
    )
    p_harness.add_argument(
        "--param",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="Flow parameter (repeatable), e.g. --param version=1.4.2",
    )
    p_harness.set_defaults(func=_cmd_harness, config=cfg)

    p_llm = sub.add_parser(
        "llm",
        help="Send a prompt to the configured OpenAI-compatible model endpoint.",
    )
    p_llm.add_argument("prompt", nargs="?", help="Prompt text, or '-' to read stdin.")
    p_llm.add_argument("--system", help="Optional system message.")
    p_llm.add_argument("--base-url", help="Endpoint root (default: AGENTFLOW_LLM_BASE_URL).")
    p_llm.add_argument("--model", help="Model name (default: AGENTFLOW_LLM_MODEL).")
    p_llm.add_argument("--timeout", type=float, help="Request timeout in seconds.")
    p_llm.add_argument("--temperature", type=float, help="Sampling temperature.")
    p_llm.add_argument("--max-tokens", type=int, help="Maximum tokens to generate.")
    p_llm.add_argument("--check", action="store_true", help="Print the resolved config and ping the endpoint.")
    p_llm.add_argument("--list-models", action="store_true", help="List model ids the endpoint serves.")
    p_llm.add_argument("--json", action="store_true", help="Emit JSON instead of raw text.")
    p_llm.set_defaults(func=_cmd_llm)

    p_agent = sub.add_parser(
        "agent", parents=[vflags], help="Plan a goal into actions and drive the harness to achieve it."
    )
    p_agent.add_argument("input", help="Path to notes (.txt) or a parsed spec (.toml).")
    p_agent.add_argument("--goal", required=True, help="Natural-language goal to achieve.")
    p_agent.add_argument(
        "--planner",
        choices=["flow", "dag", "llm"],
        default="flow",
        help="Planning strategy (default: flow). 'llm' calls the configured model endpoint.",
    )
    p_agent.add_argument("--llm-base-url", help="Override AGENTFLOW_LLM_BASE_URL for --planner llm.")
    p_agent.add_argument("--llm-model", help="Override AGENTFLOW_LLM_MODEL for --planner llm.")
    p_agent.add_argument("--max-attempts", type=int, default=3, help="Retries per action.")
    p_agent.add_argument("--max-replans", type=int, default=1, help="Re-plans allowed on failure.")
    p_agent.add_argument(
        "--keep-going", action="store_true", help="Continue after an action fails."
    )
    p_agent.add_argument("--trace", action="store_true", help="Print the run timeline.")
    p_agent.set_defaults(func=_cmd_agent)

    p_runbook = sub.add_parser(
        "runbook",
        parents=[vflags],
        help="Execute a runbook (real shell/http/check/webhook steps) and persist the run.",
    )
    p_runbook.add_argument("input", nargs="?", help="Path or URL to a runbook (.json), or use --name/--live.")
    p_runbook.add_argument("--name", help="Runbook name from agentflow.toml (e.g. incident, deploy).")
    p_runbook.add_argument(
        "--live",
        metavar="NAME",
        help="Fetch runbook JSON from the live dashboard API (/api/runbooks/<name>) and execute.",
    )
    p_runbook.add_argument("--store", default=cfg.store_abs(), help="SQLite run store.")
    p_runbook.add_argument("--goal", help="Optional goal/description recorded with the run.")
    p_runbook.add_argument("--max-attempts", type=int, default=1, help="Retries per step.")
    p_runbook.add_argument("--keep-going", action="store_true", help="Continue after a step fails.")
    p_runbook.add_argument("--validate-only", action="store_true", help="Validate without running.")
    p_runbook.add_argument(
        "--refresh-dashboard",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Regenerate dashboard.html after the run (default: on).",
    )
    p_runbook.add_argument(
        "--export",
        metavar="PATH",
        help="Write a compliance audit report (.md or .json) for this run.",
    )
    p_runbook.set_defaults(func=_cmd_runbook, config=cfg)

    p_runs = sub.add_parser("runs", help="Query persisted runs (the audit trail).")
    p_runs.add_argument("--store", default=cfg.store_abs(), help="SQLite run store.")
    p_runs.add_argument("--id", help="Show a single run by id.")
    p_runs.add_argument("--status", help="Filter list by status (running/passed/failed).")
    p_runs.add_argument("--limit", type=int, default=50, help="Max runs to list.")
    p_runs.add_argument("--stats", action="store_true", help="Show aggregate stats.")
    p_runs.add_argument(
        "--verify",
        action="store_true",
        help="Verify the tamper-evident hash chain for --id.",
    )
    p_runs.add_argument("--json", action="store_true", help="JSON output (with --id).")
    p_runs.add_argument(
        "--export",
        metavar="PATH",
        help="Export audit report for --id (.md, .json, or .zip evidence bundle).",
    )
    p_runs.add_argument(
        "--bundle",
        action="store_true",
        help="With --export, write a signed evidence bundle (.zip).",
    )
    p_runs.set_defaults(func=_cmd_runs, config=cfg)

    p_dash = sub.add_parser(
        "dashboard", help="Render the run history as an HTML dashboard (file or live server)."
    )
    p_dash.add_argument("--store", default=cfg.store_abs(), help="SQLite run store.")
    p_dash.add_argument("-o", "--output", help="Write a static HTML file (default from config).")
    p_dash.add_argument("--title", default=cfg.dashboard_title, help="Dashboard title.")
    p_dash.add_argument("--serve", action="store_true", help="Serve a live dashboard instead.")
    p_dash.add_argument("--host", default=cfg.dashboard_host, help="Serve host.")
    p_dash.add_argument("--port", type=int, default=cfg.dashboard_port, help="Serve port.")
    p_dash.set_defaults(func=_cmd_dashboard, config=cfg)

    p_admin = sub.add_parser(
        "admin",
        help="Admin control plane: list and run any registered action (parity with /admin UI).",
    )
    admin_sub = p_admin.add_subparsers(dest="admin_command", required=True)

    p_admin_list = admin_sub.add_parser("list", help="List registered admin actions.")
    p_admin_list.add_argument("--domain", help="Filter by domain (config, spec, runbook, …).")
    p_admin_list.add_argument("--json", action="store_true", help="JSON catalog output.")
    p_admin_list.set_defaults(
        func=_cmd_admin, config=cfg, store=cfg.store_abs(), admin_command="list"
    )

    p_admin_domains = admin_sub.add_parser("domains", help="List action domains.")
    p_admin_domains.set_defaults(
        func=_cmd_admin, config=cfg, store=cfg.store_abs(), admin_command="domains"
    )

    p_admin_run = admin_sub.add_parser("run", help="Execute an admin action by id.")
    p_admin_run.add_argument("action", help="Action id (e.g. runbook.execute, spec.lint).")
    p_admin_run.add_argument(
        "-p",
        "--param",
        action="append",
        metavar="KEY=VALUE",
        help="Action parameter (repeatable).",
    )
    p_admin_run.add_argument("--params", help="JSON object of parameters.")
    p_admin_run.add_argument("--store", default=cfg.store_abs(), help="SQLite run store.")
    p_admin_run.add_argument("--json", action="store_true", help="JSON result output.")
    p_admin_run.set_defaults(func=_cmd_admin, config=cfg, admin_command="run")

    p_nsv = sub.add_parser(
        "nsv",
        help="Modular NSVs: list/validate/show/run primitives and pre-built compounds.",
    )
    nsv_sub = p_nsv.add_subparsers(dest="nsv_command", required=True)

    p_nsv_derive = nsv_sub.add_parser(
        "derive", help="Derive an explicit NSV definition for every name in a spec."
    )
    p_nsv_derive.add_argument("input", help="Path to notes (.txt) or a parsed spec (.toml).")
    p_nsv_derive.add_argument("-o", "--output", help="Write definitions TOML here (else stdout).")
    p_nsv_derive.set_defaults(func=_cmd_nsv, nsv_command="derive")

    p_nsv_list = nsv_sub.add_parser("list", help="List primitives and compounds with ports.")
    p_nsv_list.add_argument("input", help="Path to NSV definitions (.toml or .json).")
    p_nsv_list.set_defaults(func=_cmd_nsv, nsv_command="list")

    p_nsv_validate = nsv_sub.add_parser("validate", help="Validate port compatibility/refs.")
    p_nsv_validate.add_argument("input", help="Path to NSV definitions (.toml or .json).")
    p_nsv_validate.set_defaults(func=_cmd_nsv, nsv_command="validate")

    p_nsv_show = nsv_sub.add_parser("show", help="Show one NSV: ports, decomposition, consumers.")
    p_nsv_show.add_argument("input", help="Path to NSV definitions (.toml or .json).")
    p_nsv_show.add_argument("name", help="Primitive or compound NSV name.")
    p_nsv_show.set_defaults(func=_cmd_nsv, nsv_command="show")

    p_nsv_export = nsv_sub.add_parser(
        "export", help="Explicit technical reference of every NSV + composite (md/json)."
    )
    p_nsv_export.add_argument("input", help="Path to NSV definitions (.toml or .json).")
    p_nsv_export.add_argument(
        "-f", "--format", choices=["md", "json"], default="md", help="Output format (default md)."
    )
    p_nsv_export.add_argument("-o", "--output", help="Write to this path instead of stdout.")
    p_nsv_export.add_argument("--title", default="NSV Reference", help="Reference document title.")
    p_nsv_export.set_defaults(func=_cmd_nsv, nsv_command="export")

    p_nsv_scaffold = nsv_sub.add_parser(
        "scaffold", help="Generate editable code patterns for every NSV + composite."
    )
    p_nsv_scaffold.add_argument("input", help="Path to NSV definitions (.toml or .json).")
    p_nsv_scaffold.add_argument(
        "-o", "--output", default="generated", help="Output directory (default: generated)."
    )
    p_nsv_scaffold.add_argument(
        "--package", default="nsv_processes", help="Package name (default: nsv_processes)."
    )
    p_nsv_scaffold.set_defaults(func=_cmd_nsv, nsv_command="scaffold")

    p_nsv_run = nsv_sub.add_parser("run", help="Run a compound (or primitive) through the harness.")
    p_nsv_run.add_argument("input", help="Path to NSV definitions (.toml or .json).")
    p_nsv_run.add_argument("name", help="Compound or primitive NSV name to run.")
    p_nsv_run.add_argument("--trace", action="store_true", help="Print the run timeline.")
    p_nsv_run.set_defaults(func=_cmd_nsv, nsv_command="run")

    p_run = sub.add_parser(
        "run", parents=[vflags], help="Run code-gen agents over flows with verification gates."
    )
    p_run.add_argument("input", help="Path to notes (.txt) or a parsed spec (.toml).")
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
    cfg = bootstrap()
    parser = build_parser(cfg)
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except BrokenPipeError:
        # Downstream consumer (e.g. `head`) closed the pipe; exit quietly.
        try:
            sys.stdout.close()
        except Exception:
            pass
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
