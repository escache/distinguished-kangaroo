"""Compile executable graph specifications into Harness-ready artifacts."""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .context import ProcessResult, RunContext
from .graph_architecture import SystemExecutionSpec
from .graph_events import EVENT_LABELS
from .graph_lifecycle import NodeLifecycleState, NodeLifecycleTracker
from .graph_schema import ExecutionGraph, ExecutionNode
from .gates import make_guard
from .harness import Guard, Harness
from .registry import ProcessFn, ProcessRegistry
from .schema import Component, Flow, Spec

if TYPE_CHECKING:
    pass


@dataclass
class GraphBundle:
    """Compiled executable graph — ready for :class:`GraphExecutor`."""

    graph: ExecutionGraph
    spec: Spec
    registry: ProcessRegistry
    guard: Guard | None
    flow_name: str = "execution_graph"
    system: SystemExecutionSpec | None = None

    def harness(self, **kwargs) -> Harness:
        max_attempts = kwargs.pop("max_attempts", 3)
        if self.system and kwargs.get("max_attempts") is None:
            # Per-node retry resolved at compile; harness default applies
            pass
        return Harness(
            self.spec,
            registry=self.registry,
            guard=self.guard,
            max_attempts=max_attempts,
            **kwargs,
        )


def compile_system(system: SystemExecutionSpec, *, flow_name: str = "execution_graph") -> GraphBundle:
    bundle = compile_graph(system.to_legacy_graph(), flow_name=flow_name)
    bundle.system = system
    return bundle


def _relay_id(node_id: str, stage: str) -> str:
    return f"{node_id}__relay_{stage}"


def _execute_id(node_id: str) -> str:
    return f"{node_id}__execute"


def _gates_for_policy(graph: ExecutionGraph, policy_names: list[str]) -> list[str]:
    gates: list[str] = []
    for name in policy_names:
        policy = graph.policies.get(name)
        if not policy:
            gates.append(f"exists {name}")
            continue
        for cond in policy.conditions:
            gates.append(cond)
    return gates


def _gates_for_verifies(node: ExecutionNode) -> list[str]:
    mapping = {
        "checksum": "exit == 0",
        "state": "exit == 0",
        "timeout": "exit == 0",
    }
    gates: list[str] = []
    for verify in node.verifies:
        key = verify.lower().replace(" ", "_")
        gates.append(mapping.get(key, f"exists {verify}"))
    return gates


def _build_execute_process(node: ExecutionNode) -> ProcessFn:
    verbs = node.executes or ["noop"]
    tag = node.id
    action_id = _execute_id(node.id)

    def process(ctx: RunContext) -> ProcessResult:
        logs: list[str] = []
        for verb in verbs:
            v = verb.lower().strip()
            if v == "wait":
                time.sleep(0.01)
                logs.append(f"{tag}: wait")
            elif v == "echo":
                msg = f"[{tag}] echo"
                logs.append(msg)
                ctx.set(f"{tag}.stdout", msg)
            elif v == "noop":
                logs.append(f"{tag}: noop")
            else:
                logs.append(f"{tag}: {verb}")
        outputs = {o: True for o in node.outputs}
        outputs["state"] = "READY"
        outputs["exit"] = 0
        ctx.state[tag] = dict(outputs)
        if node.outputs:
            for out in node.outputs:
                ctx.set(out, True)
        return ProcessResult(action=action_id, ok=True, output=outputs, logs=logs)

    return process


def _build_relay_process(
    node_id: str, stage: str, graph: ExecutionGraph, system: SystemExecutionSpec | None = None
) -> ProcessFn:
    node = graph.nodes[node_id]
    rich = system.nodes.get(node_id) if system else None

    def process(ctx: RunContext) -> ProcessResult:
        ok = True
        detail: dict = {"stage": stage, "node": node_id, "layer": stage}

        if stage in ("dependency",):
            missing = [r for r in node.requires if f"{r}__execute" not in ctx.completed]
            ok = not missing
            detail["missing"] = missing
        elif stage in ("precondition", "structural"):
            ok = node_id in graph.nodes
            if rich and rich.required_state:
                missing = [s for s in rich.required_state if ctx.get(s) is None]
                ok = ok and not missing
                detail["required_state"] = missing
        elif stage in ("semantic", "policy"):
            for pname in node.requires_policies:
                if pname not in graph.policies:
                    ok = False
                    detail["missing_policy"] = pname
                    break
            if ok and rich:
                for cid in rich.check_refs:
                    check = (system.checks.get(cid) if system else None)
                    if check is None:
                        ok = False
                        detail["missing_check"] = cid
                        break
        elif stage == "security":
            ok = True
            if rich and rich.security_policies:
                for pname in rich.security_policies:
                    if pname not in graph.policies:
                        ok = False
                        break
        elif stage in ("output", "execution_verify"):
            missing = [o for o in node.outputs if ctx.get(o) is None]
            ok = not missing
            detail["missing_outputs"] = missing
        elif stage == "runtime":
            ok = True
            detail["resources"] = rich.resource_requirements if rich else {}
        elif stage == "consensus":
            if node.consensus and node.consensus.conditions:
                ok = True
            if rich and rich.balance_ref and system:
                ok = rich.balance_ref in system.balances
        elif stage == "audit":
            payload = f"{node_id}:{time.time()}:{ctx.state.get(node_id)}"
            digest = hashlib.sha256(payload.encode()).hexdigest()
            ctx.set(f"{node_id}.audit_hash", digest)
            ctx.set(f"{node_id}.audit_ts", time.time())
            detail["hash"] = digest
        elif stage in ("state", "state_update"):
            nested = ctx.state.get(node_id)
            ok = isinstance(nested, dict) and nested.get("state") is not None
        elif stage in ("signature", "seal"):
            ok = node.audit.signature or ctx.get(f"{node_id}.audit_hash") is not None
        elif stage == "execution":
            ok = True
        else:
            ok = node_id in graph.nodes

        return ProcessResult(
            action=_relay_id(node_id, stage),
            ok=ok,
            output=detail,
            error=None if ok else f"relay {stage} failed for {node_id}",
        )

    return process


def _expand_stages(graph: ExecutionGraph, node_id: str) -> list[str]:
    relay = graph.verification_relay.stages
    stages: list[str] = []

    if "execute" in relay:
        for stage in relay:
            if stage == "execute":
                stages.append(_execute_id(node_id))
            elif stage != "execution":
                stages.append(_relay_id(node_id, stage))
        return stages

    from .graph_schema import RELAY_STAGES_AFTER_EXECUTE, RELAY_STAGES_BEFORE_EXECUTE

    before = [s for s in relay if s in RELAY_STAGES_BEFORE_EXECUTE]
    after = [s for s in relay if s in RELAY_STAGES_AFTER_EXECUTE]
    if not before and not after:
        before = [s for s in relay if s in ("precondition", "structural", "dependency", "semantic", "policy", "security")]
        after = [s for s in relay if s not in before and s != "execute"]
    for stage in before:
        stages.append(_relay_id(node_id, stage))
    stages.append(_execute_id(node_id))
    for stage in after:
        if stage == "execution":
            continue
        stages.append(_relay_id(node_id, stage))
    return stages


def compile_graph(
    graph: ExecutionGraph,
    *,
    flow_name: str = "execution_graph",
    system: SystemExecutionSpec | None = None,
) -> GraphBundle:
    spec = Spec()
    registry = ProcessRegistry()
    all_gates: dict[str, list[str]] = {}

    for node_id, node in graph.nodes.items():
        rich = system.nodes.get(node_id) if system else None
        max_retry = rich.recovery.retry.max_attempts if rich else node.on_failure.retry

        for stage in graph.verification_relay.stages:
            if stage == "execute":
                continue
            rid = _relay_id(node_id, stage)
            comp = Component(
                name=rid,
                kind="relay",
                responsibility=f"Verification — {stage} for {node_id}",
                depends_on=list(node.requires),
                relay=stage,
                section=node.phase or node.category,
            )
            gates: list[str] = []
            if stage in ("semantic", "policy"):
                gates = _gates_for_policy(graph, node.requires_policies)
            elif stage == "dependency" and node.requires:
                gates.extend(f"exists {r}" for r in node.requires)
            comp.gates = gates
            spec.add_component(comp)
            registry.register(rid, _build_relay_process(node_id, stage, graph, system))
            if gates:
                all_gates[rid] = gates

        eid = _execute_id(node_id)
        exec_comp = Component(
            name=eid,
            kind=node.category or "process",
            responsibility=node.description or f"Execute {node.id}",
            depends_on=[
                _relay_id(node_id, s)
                for s in graph.verification_relay.stages
                if s not in ("execute",) and s in ("semantic", "policy", "security", "precondition")
            ],
            produces=node.outputs + ["exit", "stdout", "state"],
            section=node.phase or node.category,
        )
        exec_gates = _gates_for_verifies(node) + _gates_for_policy(graph, node.requires_policies)
        for out in node.outputs:
            exec_gates.append(f"exists {out}")
        if rich:
            exec_gates.extend(rich.success_criteria)
        exec_comp.gates = exec_gates
        spec.add_component(exec_comp)
        registry.register(eid, _build_execute_process(node))
        if exec_gates:
            all_gates[eid] = exec_gates
        _ = max_retry  # reserved for per-action harness wiring

    for edge in graph.edges:
        comp = spec.components.get(_execute_id(edge.to_node))
        if comp and edge.from_node not in comp.depends_on:
            comp.depends_on.append(edge.from_node)

    flow_stages: list[str] = []
    for node_id in graph.ordered_nodes():
        flow_stages.extend(_expand_stages(graph, node_id))

    spec.add_flow(Flow(name=flow_name, stages=flow_stages))

    return GraphBundle(
        graph=graph,
        spec=spec,
        registry=registry,
        guard=make_guard(all_gates, spec=spec),
        flow_name=flow_name,
        system=system,
    )


class GraphExecutor:
    """Execute a compiled graph with lifecycle tracking and audit events."""

    def __init__(self, bundle: GraphBundle, harness: Harness | None = None) -> None:
        self.bundle = bundle
        self.harness = harness or bundle.harness()
        self.tracer = self.harness.tracer
        self.lifecycle = NodeLifecycleTracker(on_transition=self._on_lifecycle)

    def _on_lifecycle(self, node_id: str, state: NodeLifecycleState, detail: str) -> None:
        kind = state.value if state.value in EVENT_LABELS else "node_validated"
        self.tracer.emit(kind, node_id, detail=detail)

    def _emit_node(self, kind: str, node_id: str, **detail: str) -> None:
        label = EVENT_LABELS.get(kind, kind)
        self.tracer.emit(kind, node_id, detail=f"{label}: {detail}" if detail else label)

    def run(self, ctx: RunContext | None = None) -> dict:
        ctx = ctx or RunContext()
        graph = self.bundle.graph
        system = self.bundle.system

        if system:
            self.tracer.emit(
                "governance_applied",
                "",
                detail=f"mission={len(system.governance.mission.objectives)} objectives",
            )

        for node_id in graph.ordered_nodes():
            self.lifecycle.register(node_id)

        report = self.harness.run_flow(self.bundle.flow_name, ctx)

        for outcome in report.outcomes:
            action = outcome.action
            if "__execute" in action:
                nid = action.replace("__execute", "")
                if outcome.status == "passed":
                    self.lifecycle.on_execute_done(nid, True)
                    self._emit_node("node_completed", nid)
                    self.tracer.emit("audit_recorded", nid, status="passed")
                elif outcome.status == "failed":
                    self.lifecycle.on_execute_done(nid, False)
                    self._emit_node("node_failed", nid, reason=outcome.reason or "")
                    rich = system.nodes.get(nid) if system else None
                    if rich and rich.recovery.rollback.target:
                        self.tracer.emit(
                            "recovery_invoked",
                            nid,
                            detail=f"rollback={rich.recovery.rollback.target}",
                        )
            elif "__relay_" in action:
                parts = action.split("__relay_", 1)
                nid = parts[0]
                stage = parts[1] if len(parts) > 1 else ""
                passed = outcome.status == "passed"
                self.lifecycle.on_relay_stage(nid, stage, passed)
                self.tracer.emit("relay_stage", nid, status=outcome.status, detail=stage)
                if passed and stage == "consensus":
                    self._emit_node("node_consensus_reached", nid)

        return {
            "passed": report.passed,
            "summary": report.summary,
            "graph": graph.title,
            "nodes": list(graph.nodes),
            "lifecycle": self.lifecycle.snapshot(),
            "events": [e.to_dict() for e in self.tracer.events],
            "governance": system.governance.mission.objectives if system else [],
        }
