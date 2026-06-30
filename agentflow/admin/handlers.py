"""Admin action handlers — one per user-facing operation."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from ..agent import DagPlanner, FlowPlanner, HarnessAgent
from ..agents import EchoAgent, Verifier
from ..analysis import CycleError, lint
from ..config import apply_env_defaults, bootstrap, load_dotenv
from ..dashboard import render_html, write_html
from ..exporters import to_agents_md, to_markdown, to_mermaid
from ..harness import Harness
from ..orchestrator import Orchestrator
from ..parser import parse_file
from ..reports import run_to_json, run_to_markdown
from ..runbook import load as load_runbook
from ..runner import RunbookRunner
from ..runstore import RunStore
from ..scaffold import write_package
from ..spec_loader import load_spec
from .executor import AdminContext
from .registry import ActionParam, ActionDefinition, ActionResult, register


def _mask_secret(value: str) -> str:
    if not value:
        return "(not set)"
    if len(value) <= 8:
        return "***"
    return f"{value[:4]}...{value[-4:]}"


def _resolve_runbook(ctx: AdminContext, params: dict[str, Any]) -> tuple[Any, str]:
    name = params.get("name")
    path = params.get("path")
    live = params.get("live")
    if sum(1 for v in (name, path, live) if v) != 1:
        raise ValueError("provide exactly one of: name, path, or live")
    if live:
        if live not in ctx.config.runbooks:
            raise ValueError(f"unknown runbook {live!r}")
        host = os.environ.get("AGENTFLOW_LIVE_HOST", "127.0.0.1")
        url = f"http://{host}:{ctx.config.dashboard_port}/api/runbooks/{live}"
        return load_runbook(url), url
    if name:
        if name not in ctx.config.runbooks:
            raise ValueError(f"unknown runbook {name!r}")
        path = ctx.config.resolve(ctx.config.runbooks[name])
    return load_runbook(path), path


def _harness_report_dict(report) -> dict[str, Any]:
    return {
        "summary": report.summary,
        "passed": report.passed,
        "outcomes": [
            {
                "action": o.action,
                "status": o.status,
                "attempts": o.attempts,
                "error": (o.result.error if o.result else None) or o.reason or None,
            }
            for o in report.outcomes
        ],
        "exit_code": 0 if report.passed else 2,
    }


# --------------------------------------------------------------------------- #
# config
# --------------------------------------------------------------------------- #
def _config_show(ctx: AdminContext, _params: dict) -> dict:
    cfg = ctx.config
    return {
        "project_root": cfg.project_root,
        "config_path": cfg.config_path,
        "store_path": cfg.store_abs(),
        "dashboard_html": cfg.dashboard_html_abs(),
        "dashboard_port": cfg.dashboard_port,
        "runbooks": cfg.runbooks,
        "spec_path": cfg.resolve(cfg.spec_path),
        "seed_on_setup": cfg.seed_on_setup,
    }


def _config_ensure_dirs(ctx: AdminContext, _params: dict) -> dict:
    ctx.config.ensure_dirs()
    return {"ok": True, "store": ctx.config.store_abs(), "dashboard": ctx.config.dashboard_html_abs()}


def _config_bootstrap(ctx: AdminContext, _params: dict) -> dict:
    cfg = bootstrap(ctx.config.project_root)
    return {"project_root": cfg.project_root, "config_path": cfg.config_path}


# --------------------------------------------------------------------------- #
# env
# --------------------------------------------------------------------------- #
def _env_show(ctx: AdminContext, params: dict) -> dict:
    keys = params.get("keys") or [
        "SLACK_WEBHOOK_URL",
        "HEALTH_CHECK_URL",
        "AGENTFLOW_STORE",
        "AGENTFLOW_DASHBOARD_HOST",
        "AGENTFLOW_DASHBOARD_PORT",
    ]
    if isinstance(keys, str):
        keys = [k.strip() for k in keys.split(",") if k.strip()]
    suggested = f"http://127.0.0.1:{ctx.config.dashboard_port}/api/runs"
    out = {}
    for key in keys:
        value = os.environ.get(key, "")
        default = ctx.config.env_defaults.get(key)
        source = "environment"
        if not value and default:
            value = default
            source = "agentflow.toml [env]"
        elif not value:
            source = "unset"
        masked = _mask_secret(value) if key.endswith("_URL") or "WEBHOOK" in key else (value or "(not set)")
        entry = {"value": masked, "source": source}
        if key == "HEALTH_CHECK_URL" and not os.environ.get(key) and not default:
            entry["suggested"] = suggested
        out[key] = entry
    return out


# --------------------------------------------------------------------------- #
# spec
# --------------------------------------------------------------------------- #
def _spec_parse(ctx: AdminContext, params: dict) -> dict:
    input_path = params["input"]
    if input_path.endswith(".toml"):
        spec = load_spec(input_path)
    else:
        spec = parse_file(input_path)
    text = spec.to_toml()
    output = params.get("output")
    if output:
        Path(output).write_text(text + "\n", encoding="utf-8")
        return {"written": output, "components": len(spec.components), "flows": len(spec.flows)}
    return {"components": len(spec.components), "flows": len(spec.flows), "toml": text}


def _spec_list(ctx: AdminContext, params: dict) -> dict:
    spec = load_spec(params["input"])
    return {
        "component_count": len(spec.components),
        "flow_count": len(spec.flows),
        "components": [
            {"name": n, "kind": c.kind, "depends_on": c.depends_on}
            for n, c in sorted(spec.components.items())
        ],
        "flows": [{"name": f.name, "stages": f.stages} for f in spec.flows],
    }


def _spec_lint(ctx: AdminContext, params: dict) -> dict:
    report = lint(load_spec(params["input"]))
    data = report.to_dict()
    strict = params.get("strict", False)
    if strict and report.has_blocking_issues:
        data["exit_code"] = 1
    return data


def _spec_export(ctx: AdminContext, params: dict) -> dict:
    spec = load_spec(params["input"])
    fmt = params.get("format", "agents-md")
    title = params.get("title", "Project")
    if fmt == "agents-md":
        text = to_agents_md(spec, title=title)
    elif fmt == "markdown":
        text = to_markdown(spec, title=title)
    elif fmt == "mermaid":
        text = to_mermaid(
            spec,
            source=params.get("graph", "flows"),
            max_edges=int(params.get("max_edges", 400)),
        )
    else:
        raise ValueError(f"unknown format {fmt!r}")
    output = params.get("output")
    if output:
        Path(output).write_text(text + "\n", encoding="utf-8")
        return {"written": output, "format": fmt, "bytes": len(text)}
    return {"format": fmt, "content": text}


def _spec_scaffold(ctx: AdminContext, params: dict) -> dict:
    spec = load_spec(params["input"])
    summary = write_package(
        spec,
        params.get("output", "generated"),
        package_name=params.get("package", "processes"),
    )
    return summary


# --------------------------------------------------------------------------- #
# harness
# --------------------------------------------------------------------------- #
def _harness_run(ctx: AdminContext, params: dict) -> dict:
    spec = load_spec(params["input"])
    harness = Harness(
        spec,
        max_attempts=int(params.get("max_attempts", 3)),
        stop_on_failure=not params.get("keep_going", False),
    )
    from ..context import RunContext

    run_ctx = RunContext()
    mode = params.get("mode", "flow")
    try:
        if mode == "dag":
            report = harness.run_dag(run_ctx)
        elif mode == "flow":
            flow = params.get("flow")
            if not flow:
                if not spec.flows:
                    raise ValueError("no flows in spec")
                flow = spec.flows[0].name
            report = harness.run_flow(flow, run_ctx)
        else:
            raise ValueError("mode must be flow or dag")
    except CycleError as exc:
        return {"error": str(exc), "exit_code": 1}
    result = _harness_report_dict(report)
    if params.get("trace"):
        result["trace"] = harness.tracer.timeline()
    return result


# --------------------------------------------------------------------------- #
# agent
# --------------------------------------------------------------------------- #
def _agent_achieve(ctx: AdminContext, params: dict) -> dict:
    spec = load_spec(params["input"])
    harness = Harness(
        spec,
        max_attempts=int(params.get("max_attempts", 3)),
        stop_on_failure=not params.get("keep_going", False),
    )
    planner = DagPlanner() if params.get("planner", "flow") == "dag" else FlowPlanner()
    agent = HarnessAgent(harness, planner=planner, max_replans=int(params.get("max_replans", 1)))
    try:
        report = agent.achieve(params["goal"])
    except CycleError as exc:
        return {"error": str(exc), "exit_code": 1}
    result = {
        "goal": params["goal"],
        "plan": report.plan,
        "achieved": report.achieved,
        "summary": report.summary,
        "outcomes": _harness_report_dict(report)["outcomes"],
        "exit_code": 0 if report.achieved else 2,
    }
    if params.get("trace"):
        result["trace"] = harness.tracer.timeline()
    return result


# --------------------------------------------------------------------------- #
# orchestrator
# --------------------------------------------------------------------------- #
def _orchestrator_run(ctx: AdminContext, params: dict) -> dict:
    spec = load_spec(params["input"])
    orch = Orchestrator(
        spec,
        agent=EchoAgent(),
        verifier=Verifier(),
        max_attempts=int(params.get("max_attempts", 3)),
        stop_on_failure=not params.get("keep_going", False),
    )
    mode = params.get("mode", "flow")
    try:
        if mode == "dag":
            report = orch.run_dag()
            reports = [report]
        elif mode == "all":
            reports = orch.run_all()
        else:
            flow = params.get("flow")
            if not flow:
                if not spec.flows:
                    raise ValueError("no flows in spec")
                flow = spec.flows[0].name
            reports = [orch.run_flow_by_name(flow)]
    except CycleError as exc:
        return {"error": str(exc), "exit_code": 1}
    overall = all(r.passed for r in reports)
    return {
        "reports": [
            {
                "name": getattr(r, "flow_name", None) or getattr(r, "name", "dag"),
                "summary": r.summary,
                "passed": r.passed,
            }
            for r in reports
        ],
        "exit_code": 0 if overall else 2,
    }


# --------------------------------------------------------------------------- #
# runbook
# --------------------------------------------------------------------------- #
def _runbook_list(ctx: AdminContext, _params: dict) -> dict:
    return {
        "runbooks": {
            name: ctx.config.resolve(path) for name, path in ctx.config.runbooks.items()
        }
    }


def _runbook_validate(ctx: AdminContext, params: dict) -> dict:
    runbook, source = _resolve_runbook(ctx, params)
    problems = runbook.validate()
    return {
        "source": source,
        "name": runbook.name,
        "steps": len(runbook.steps),
        "valid": not problems,
        "problems": problems,
        "exit_code": 0 if not problems else 1,
    }


def _runbook_execute(ctx: AdminContext, params: dict) -> dict:
    runbook, source = _resolve_runbook(ctx, params)
    problems = runbook.validate()
    if problems:
        return {"valid": False, "problems": problems, "exit_code": 1}
    store = RunStore(ctx.store_abs)
    try:
        runner = RunbookRunner(
            store=store,
            max_attempts=int(params.get("max_attempts", 1)),
            stop_on_failure=not params.get("keep_going", False),
        )
        record = runner.run(runbook, goal=params.get("goal", ""))
        stored = store.get_run(record.run_id)
        result = {
            "source": source,
            "run_id": record.run_id,
            "summary": record.summary,
            "passed": record.passed,
            "steps": stored.get("steps", []) if stored else [],
            "exit_code": 0 if record.passed else 2,
        }
        if params.get("refresh_dashboard", True):
            write_html(store, ctx.config.dashboard_html_abs(), title=ctx.config.dashboard_title)
            result["dashboard"] = ctx.config.dashboard_html_abs()
        return result
    finally:
        store.close()


# --------------------------------------------------------------------------- #
# runs
# --------------------------------------------------------------------------- #
def _runs_list(ctx: AdminContext, params: dict) -> dict:
    store = RunStore(ctx.store_abs)
    try:
        return {
            "runs": store.list_runs(
                status=params.get("status") or None,
                limit=int(params.get("limit", 50)),
            )
        }
    finally:
        store.close()


def _runs_get(ctx: AdminContext, params: dict) -> dict:
    store = RunStore(ctx.store_abs)
    try:
        run = store.get_run(params["id"])
        if not run:
            return {"error": f"no run {params['id']!r}", "exit_code": 1}
        return {"run": run}
    finally:
        store.close()


def _runs_stats(ctx: AdminContext, _params: dict) -> dict:
    store = RunStore(ctx.store_abs)
    try:
        return store.stats()
    finally:
        store.close()


def _runs_verify(ctx: AdminContext, params: dict) -> dict:
    store = RunStore(ctx.store_abs)
    try:
        result = store.verify_chain(params["id"])
        if result is None:
            return {"error": f"no run {params['id']!r}", "exit_code": 1}
        result["exit_code"] = 0 if result["ok"] else 1
        return result
    finally:
        store.close()


def _runs_export(ctx: AdminContext, params: dict) -> dict:
    store = RunStore(ctx.store_abs)
    try:
        run = store.get_run(params["id"])
        if not run:
            return {"error": f"no run {params['id']!r}", "exit_code": 1}
        fmt = params.get("format", "markdown")
        text = run_to_json(run) if fmt == "json" else run_to_markdown(run)
        output = params.get("output")
        if output:
            Path(output).parent.mkdir(parents=True, exist_ok=True)
            Path(output).write_text(text + "\n", encoding="utf-8")
            return {"written": output, "format": fmt}
        return {"format": fmt, "content": text}
    finally:
        store.close()


def _runs_delete(ctx: AdminContext, params: dict) -> dict:
    store = RunStore(ctx.store_abs)
    try:
        deleted = store.delete_run(params["id"])
        if not deleted:
            return {"deleted": False, "error": f"no run {params['id']!r}", "exit_code": 1}
        return {"deleted": True, "id": params["id"]}
    finally:
        store.close()


# --------------------------------------------------------------------------- #
# dashboard
# --------------------------------------------------------------------------- #
def _dashboard_render(ctx: AdminContext, params: dict) -> dict:
    store = RunStore(ctx.store_abs)
    try:
        output = params.get("output") or ctx.config.dashboard_html_abs()
        title = params.get("title") or ctx.config.dashboard_title
        write_html(store, output, title=title)
        return {"written": output, "title": title}
    finally:
        store.close()


def _dashboard_html(ctx: AdminContext, params: dict) -> dict:
    store = RunStore(ctx.store_abs)
    try:
        title = params.get("title") or ctx.config.dashboard_title
        return {"html": render_html(store, title=title)}
    finally:
        store.close()


# --------------------------------------------------------------------------- #
# setup
# --------------------------------------------------------------------------- #
def _setup_run(ctx: AdminContext, params: dict) -> dict:
    ctx.config.ensure_dirs()
    store = RunStore(ctx.store_abs)
    results = []
    try:
        if params.get("seed", ctx.config.seed_on_setup) and ctx.config.runbooks:
            runner = RunbookRunner(store=store)
            for name, rel in ctx.config.runbooks.items():
                path = ctx.config.resolve(rel)
                runbook = load_runbook(path)
                problems = runbook.validate()
                if problems:
                    results.append({"name": name, "skipped": problems[0]})
                    continue
                record = runner.run(runbook, goal=f"setup:{name}")
                results.append({"name": name, "run_id": record.run_id, "status": record.status})
        write_html(store, ctx.config.dashboard_html_abs(), title=ctx.config.dashboard_title)
        return {
            "store": ctx.store_abs(),
            "dashboard": ctx.config.dashboard_html_abs(),
            "seeded": results,
            "stats": store.stats(),
        }
    finally:
        store.close()


def _register_all() -> None:
    specs = [
        ("config.show", "config", "Show project configuration", [], _config_show),
        ("config.ensure_dirs", "config", "Create store/dashboard directories", [], _config_ensure_dirs),
        ("config.bootstrap", "config", "Reload .env and configuration", [], _config_bootstrap),
        (
            "env.show",
            "env",
            "Show integration environment variables (masked)",
            [ActionParam("keys", "string", "Comma-separated keys (optional)", False)],
            _env_show,
        ),
        (
            "spec.parse",
            "spec",
            "Parse notes or TOML into spec TOML",
            [
                ActionParam("input", "string", "Path to .txt or .toml", True),
                ActionParam("output", "string", "Write TOML here (optional)"),
            ],
            _spec_parse,
        ),
        (
            "spec.list",
            "spec",
            "List components and flows",
            [ActionParam("input", "string", "Path to notes or spec", True)],
            _spec_list,
        ),
        (
            "spec.lint",
            "spec",
            "Lint spec for cycles and undefined refs",
            [
                ActionParam("input", "string", "Path to notes or spec", True),
                ActionParam("strict", "boolean", "Fail on blocking issues", False, False),
            ],
            _spec_lint,
        ),
        (
            "spec.export",
            "spec",
            "Export spec to agents-md, markdown, or mermaid",
            [
                ActionParam("input", "string", "Path to notes or spec", True),
                ActionParam(
                    "format",
                    "choice",
                    "Output format",
                    False,
                    "agents-md",
                    ["agents-md", "markdown", "mermaid"],
                ),
                ActionParam("title", "string", "Document title", False, "Project"),
                ActionParam("graph", "choice", "Mermaid graph source", False, "flows", ["flows", "deps"]),
                ActionParam("max_edges", "integer", "Mermaid edge cap", False, 400),
                ActionParam("output", "string", "Write to file (optional)"),
            ],
            _spec_export,
        ),
        (
            "spec.scaffold",
            "spec",
            "Generate process function package",
            [
                ActionParam("input", "string", "Path to notes or spec", True),
                ActionParam("output", "string", "Output directory", False, "generated"),
                ActionParam("package", "string", "Package name", False, "processes"),
            ],
            _spec_scaffold,
        ),
        (
            "harness.run",
            "harness",
            "Execute harness over a flow or DAG",
            [
                ActionParam("input", "string", "Path to notes or spec", True),
                ActionParam("mode", "choice", "flow or dag", False, "flow", ["flow", "dag"]),
                ActionParam("flow", "string", "Flow name (flow mode)"),
                ActionParam("max_attempts", "integer", "Retries per action", False, 3),
                ActionParam("keep_going", "boolean", "Continue after failure", False, False),
                ActionParam("trace", "boolean", "Include trace timeline", False, False),
            ],
            _harness_run,
        ),
        (
            "agent.achieve",
            "agent",
            "Plan and achieve a natural-language goal",
            [
                ActionParam("input", "string", "Path to notes or spec", True),
                ActionParam("goal", "string", "Goal to achieve", True),
                ActionParam("planner", "choice", "Planner", False, "flow", ["flow", "dag"]),
                ActionParam("max_attempts", "integer", "Retries per action", False, 3),
                ActionParam("max_replans", "integer", "Re-plans on failure", False, 1),
                ActionParam("keep_going", "boolean", "Continue after failure", False, False),
                ActionParam("trace", "boolean", "Include trace timeline", False, False),
            ],
            _agent_achieve,
        ),
        (
            "orchestrator.run",
            "orchestrator",
            "Run code-gen orchestrator (EchoAgent + Verifier)",
            [
                ActionParam("input", "string", "Path to notes or spec", True),
                ActionParam("mode", "choice", "flow, all, or dag", False, "flow", ["flow", "all", "dag"]),
                ActionParam("flow", "string", "Flow name (flow mode)"),
                ActionParam("max_attempts", "integer", "Retries per stage", False, 3),
                ActionParam("keep_going", "boolean", "Continue after failure", False, False),
            ],
            _orchestrator_run,
        ),
        ("runbook.list", "runbook", "List configured runbooks", [], _runbook_list),
        (
            "runbook.validate",
            "runbook",
            "Validate a runbook without executing",
            [
                ActionParam("name", "string", "Runbook name from config"),
                ActionParam("path", "string", "Path to runbook JSON"),
                ActionParam("live", "string", "Fetch from live API by name"),
            ],
            _runbook_validate,
        ),
        (
            "runbook.execute",
            "runbook",
            "Execute a runbook and persist to the audit trail",
            [
                ActionParam("name", "string", "Runbook name from config"),
                ActionParam("path", "string", "Path to runbook JSON"),
                ActionParam("live", "string", "Fetch from live API by name"),
                ActionParam("goal", "string", "Goal recorded with the run", False, ""),
                ActionParam("max_attempts", "integer", "Retries per step", False, 1),
                ActionParam("keep_going", "boolean", "Continue after failure", False, False),
                ActionParam("refresh_dashboard", "boolean", "Refresh dashboard.html", False, True),
            ],
            _runbook_execute,
        ),
        (
            "runs.list",
            "runs",
            "List persisted runs",
            [
                ActionParam("status", "choice", "Filter status", False, "", ["", "passed", "failed", "running"]),
                ActionParam("limit", "integer", "Max runs", False, 50),
            ],
            _runs_list,
        ),
        (
            "runs.get",
            "runs",
            "Get a single run with steps",
            [ActionParam("id", "string", "Run id", True)],
            _runs_get,
        ),
        ("runs.stats", "runs", "Aggregate run statistics", [], _runs_stats),
        (
            "runs.verify",
            "runs",
            "Verify the tamper-evident hash chain of a run",
            [ActionParam("id", "string", "Run id", True)],
            _runs_verify,
        ),
        (
            "runs.export",
            "runs",
            "Export compliance audit report for a run",
            [
                ActionParam("id", "string", "Run id", True),
                ActionParam("format", "choice", "markdown or json", False, "markdown", ["markdown", "json"]),
                ActionParam("output", "string", "Write to file (optional)"),
            ],
            _runs_export,
        ),
        (
            "runs.delete",
            "runs",
            "Delete a run and its steps from the store",
            [ActionParam("id", "string", "Run id", True)],
            _runs_delete,
        ),
        (
            "dashboard.render",
            "dashboard",
            "Write static dashboard HTML",
            [
                ActionParam("output", "string", "Output path (default from config)"),
                ActionParam("title", "string", "Dashboard title"),
            ],
            _dashboard_render,
        ),
        (
            "dashboard.html",
            "dashboard",
            "Return dashboard HTML (no write)",
            [ActionParam("title", "string", "Dashboard title")],
            _dashboard_html,
        ),
        (
            "setup.run",
            "setup",
            "One-time setup: dirs, seed runbooks, dashboard",
            [ActionParam("seed", "boolean", "Seed configured runbooks", False, True)],
            _setup_run,
        ),
    ]
    for action_id, domain, description, params, handler in specs:
        register(
            ActionDefinition(
                id=action_id,
                domain=domain,
                description=description,
                params=params,
                handler=handler,
            )
        )


_register_all()
