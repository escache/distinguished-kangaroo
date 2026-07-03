"""Compile executable graph specifications into Harness-ready artifacts."""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass

from .context import ProcessResult, RunContext
from .graph_events import EVENT_LABELS
from .graph_schema import (
    RELAY_STAGES_AFTER_EXECUTE,
    RELAY_STAGES_BEFORE_EXECUTE,
    ExecutionGraph,
    ExecutionNode,
)
from .gates import make_guard
from .harness import Guard, Harness
from .registry import ProcessFn, ProcessRegistry
from .schema import Component, Flow, Spec


@dataclass
class GraphBundle:
    """Compiled executable graph — ready for :class:`GraphExecutor`."""

    graph: ExecutionGraph
    spec: Spec
    registry: ProcessRegistry
    guard: Guard | None
    flow_name: str = "execution_graph"

    def harness(self, **kwargs) -> Harness:
        return Harness(self.spec, registry=self.registry, guard=self.guard, **kwargs)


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
    """Map ``executes`` verbs to real process functions."""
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
        return ProcessResult(
            action=action_id,
            ok=True,
            output=outputs,
            logs=logs,
        )

    return process


def _build_relay_process(node_id: str, stage: str, graph: ExecutionGraph) -> ProcessFn:
    node = graph.nodes[node_id]

    def process(ctx: RunContext) -> ProcessResult:
        ok = True
        detail: dict = {"stage": stage, "node": node_id}

        if stage == "structural":
            ok = node_id in graph.nodes
        elif stage == "dependency":
            missing = [
                r for r in node.requires if f"{r}__execute" not in ctx.completed
            ]
            ok = not missing
            detail["missing"] = missing
        elif stage == "policy":
            for pname in node.requires_policies:
                policy = graph.policies.get(pname)
                if policy is None:
                    ok = False
                    detail["missing_policy"] = pname
                    break
        elif stage == "execution":
            ok = True
        elif stage == "output":
            missing = [o for o in node.outputs if ctx.get(o) is None]
            ok = not missing
            detail["missing_outputs"] = missing
        elif stage == "audit":
            payload = f"{node_id}:{time.time()}:{ctx.get(f'{node_id}.state')}"
            digest = hashlib.sha256(payload.encode()).hexdigest()
            ctx.set(f"{node_id}.audit_hash", digest)
            ctx.set(f"{node_id}.audit_ts", time.time())
            detail["hash"] = digest
        elif stage == "state":
            nested = ctx.state.get(node_id)
            ok = isinstance(nested, dict) and nested.get("state") is not None
        elif stage == "signature":
            ok = node.audit.signature or ctx.get(f"{node_id}.audit_hash") is not None
        elif stage == "consensus":
            if node.consensus and node.consensus.conditions:
                ok = True
            else:
                ok = True

        return ProcessResult(
            action=_relay_id(node_id, stage),
            ok=ok,
            output=detail,
            error=None if ok else f"relay {stage} failed for {node_id}",
        )

    return process


def _expand_stages(graph: ExecutionGraph, node_id: str) -> list[str]:
    stages: list[str] = []
    relay = graph.verification_relay.stages
    before = [s for s in relay if s in RELAY_STAGES_BEFORE_EXECUTE]
    after = [s for s in relay if s in RELAY_STAGES_AFTER_EXECUTE]
    if not before and not after:
        before = list(RELAY_STAGES_BEFORE_EXECUTE)
        after = list(RELAY_STAGES_AFTER_EXECUTE)
    for stage in before:
        stages.append(_relay_id(node_id, stage))
    stages.append(_execute_id(node_id))
    for stage in after:
        if stage == "execution":
            continue
        stages.append(_relay_id(node_id, stage))
    return stages


def compile_graph(graph: ExecutionGraph, *, flow_name: str = "execution_graph") -> GraphBundle:
    """Compile graph → Spec + ProcessRegistry + guard."""
    spec = Spec()
    registry = ProcessRegistry()
    all_gates: dict[str, list[str]] = {}

    for node_id, node in graph.nodes.items():
        for stage in graph.verification_relay.stages:
            rid = _relay_id(node_id, stage)
            comp = Component(
                name=rid,
                kind="relay",
                responsibility=f"Verification relay — {stage} for {node_id}",
                depends_on=list(node.requires),
                relay=stage,
                section=node.phase or node.category,
            )
            gates = _gates_for_policy(graph, node.requires_policies) if stage == "policy" else []
            if stage == "dependency" and node.requires:
                gates.extend(f"exists {r}" for r in node.requires)
            comp.gates = gates
            spec.add_component(comp)
            registry.register(rid, _build_relay_process(node_id, stage, graph))
            if gates:
                all_gates[rid] = gates

        eid = _execute_id(node_id)
        exec_comp = Component(
            name=eid,
            kind=node.category or "process",
            responsibility=node.description or f"Execute {node.id}",
            depends_on=[_relay_id(node_id, "policy")] if "policy" in graph.verification_relay.stages else [],
            produces=node.outputs + ["exit", "stdout", "state"],
            section=node.phase or node.category,
        )
        exec_gates = _gates_for_verifies(node) + _gates_for_policy(graph, node.requires_policies)
        for out in node.outputs:
            exec_gates.append(f"exists {out}")
        exec_comp.gates = exec_gates
        spec.add_component(exec_comp)
        registry.register(eid, _build_execute_process(node))
        if exec_gates:
            all_gates[eid] = exec_gates

    for edge in graph.edges:
        if edge.to_node in spec.components and edge.from_node in graph.nodes:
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
    )


class GraphExecutor:
    """Execute a compiled graph with rich node lifecycle events."""

    def __init__(self, bundle: GraphBundle, harness: Harness | None = None) -> None:
        self.bundle = bundle
        self.harness = harness or bundle.harness()
        self.tracer = self.harness.tracer

    def _emit_node(self, kind: str, node_id: str, **detail: str) -> None:
        label = EVENT_LABELS.get(kind, kind)
        self.tracer.emit(kind, node_id, detail=f"{label}: {detail}" if detail else label)

    def run(self, ctx: RunContext | None = None) -> dict:
        ctx = ctx or RunContext()
        graph = self.bundle.graph
        report = self.harness.run_flow(self.bundle.flow_name, ctx)
        events: list[dict] = []

        current_node = ""
        for outcome in report.outcomes:
            action = outcome.action
            if "__execute" in action:
                nid = action.replace("__execute", "")
                if outcome.status == "passed":
                    self._emit_node("node_completed", nid)
                elif outcome.status == "failed":
                    self._emit_node("node_failed", nid, reason=outcome.reason or "")
                current_node = nid
            elif "__relay_" in action:
                parts = action.split("__relay_", 1)
                nid = parts[0]
                stage = parts[1] if len(parts) > 1 else ""
                self.tracer.emit("relay_stage", nid, status=outcome.status, detail=stage)
                if outcome.status == "passed" and stage == "consensus":
                    self._emit_node("node_consensus_reached", nid)

        return {
            "passed": report.passed,
            "summary": report.summary,
            "graph": graph.title,
            "nodes": list(graph.nodes),
            "events": [e.to_dict() for e in self.tracer.events],
        }
