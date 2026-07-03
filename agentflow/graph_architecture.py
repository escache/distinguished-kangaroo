"""AgentFlow execution architecture — formal model above component hierarchy.

Every node answers: why, when, how, under what conditions, what evidence,
what failures, how recovery, and how completion is proven.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# ---------------------------------------------------------------------------
# Verification pipeline layers (every node receives this directed graph)
# ---------------------------------------------------------------------------

VERIFICATION_LAYERS: dict[str, list[str]] = {
    "structural": ["schema", "required_fields", "dependencies", "cycles"],
    "semantic": ["meaning", "policies", "intent", "preconditions"],
    "runtime": ["resources", "memory", "cpu", "gpu", "network"],
    "security": ["signature", "hash", "authentication", "authorization", "integrity"],
    "execution": ["output", "side_effects", "state_changes", "performance", "timing"],
    "consensus": ["verifier_a", "verifier_b", "verifier_c", "majority"],
    "audit": ["ledger", "event", "timestamp", "signature", "seal"],
}

# Flat pipeline order for harness expansion (directed graph through layers).
DEFAULT_VERIFICATION_PIPELINE: tuple[str, ...] = (
    "precondition",
    "dependency",
    "structural",
    "semantic",
    "security",
    "execute",
    "output",
    "execution_verify",
    "runtime",
    "consensus",
    "audit",
    "state_update",
    "seal",
)

POLICY_CATEGORIES: tuple[str, ...] = (
    "security",
    "privacy",
    "resource",
    "cost",
    "trust",
    "compliance",
    "geographic",
    "network",
    "execution",
    "memory",
    "ai_usage",
    "human_approval",
    "cryptographic",
    "audit",
)


def _list_of(data: Any) -> list[str]:
    if not data:
        return []
    if isinstance(data, str):
        return [data]
    return [str(x) for x in data]


def _dict_of(data: Any) -> dict[str, str]:
    if not isinstance(data, dict):
        return {}
    return {str(k): str(v) for k, v in data.items()}


# ---------------------------------------------------------------------------
# Governance layer (everything below inherits governance)
# ---------------------------------------------------------------------------


@dataclass
class MissionDefinition:
    objectives: list[str] = field(default_factory=list)
    constraints: list[str] = field(default_factory=list)
    policy_refs: list[str] = field(default_factory=list)
    security_classification: str = ""
    risk_profile: str = ""
    compliance_requirements: list[str] = field(default_factory=list)
    success_criteria: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Any) -> "MissionDefinition":
        if not isinstance(data, dict):
            return cls()
        return cls(
            objectives=_list_of(data.get("objectives")),
            constraints=_list_of(data.get("constraints")),
            policy_refs=_list_of(data.get("policies") or data.get("policy_refs")),
            security_classification=str(data.get("security_classification", "")),
            risk_profile=str(data.get("risk_profile", "")),
            compliance_requirements=_list_of(data.get("compliance_requirements")),
            success_criteria=_list_of(data.get("success_criteria")),
        )


@dataclass
class GlobalContext:
    runtime_environment: str = ""
    resources: dict[str, Any] = field(default_factory=dict)
    agents: list[str] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    memory: dict[str, Any] = field(default_factory=dict)
    trust_anchors: list[str] = field(default_factory=list)
    cryptographic_root: str = ""

    @classmethod
    def from_dict(cls, data: Any) -> "GlobalContext":
        if not isinstance(data, dict):
            return cls()
        return cls(
            runtime_environment=str(data.get("runtime_environment", "")),
            resources=dict(data.get("resources") or {}),
            agents=_list_of(data.get("agents") or data.get("available_agents")),
            tools=_list_of(data.get("tools") or data.get("available_tools")),
            memory=dict(data.get("memory") or data.get("available_memory") or {}),
            trust_anchors=_list_of(data.get("trust_anchors")),
            cryptographic_root=str(data.get("cryptographic_root", "")),
        )


@dataclass
class ExecutionPlan:
    parallelization: bool = False
    priorities: dict[str, int] = field(default_factory=dict)
    resource_allocation: dict[str, Any] = field(default_factory=dict)
    optimizer_hints: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Any) -> "ExecutionPlan":
        if not isinstance(data, dict):
            return cls()
        return cls(
            parallelization=bool(data.get("parallelization", False)),
            priorities={str(k): int(v) for k, v in (data.get("priorities") or {}).items()},
            resource_allocation=dict(data.get("resource_allocation") or {}),
            optimizer_hints=_list_of(data.get("optimizer_hints")),
        )


@dataclass
class GovernanceLayer:
    mission: MissionDefinition = field(default_factory=MissionDefinition)
    context: GlobalContext = field(default_factory=GlobalContext)
    plan: ExecutionPlan = field(default_factory=ExecutionPlan)

    @classmethod
    def from_dict(cls, data: Any) -> "GovernanceLayer":
        if not isinstance(data, dict):
            return cls()
        return cls(
            mission=MissionDefinition.from_dict(data.get("mission") or data.get("mission_definition")),
            context=GlobalContext.from_dict(data.get("context") or data.get("global_context")),
            plan=ExecutionPlan.from_dict(data.get("plan") or data.get("execution_plan")),
        )


# ---------------------------------------------------------------------------
# First-class policy, check, balance objects
# ---------------------------------------------------------------------------


@dataclass
class PolicySpec:
    """Policy is a first-class object — nodes reference, never embed rules."""

    name: str
    category: str = "execution"
    conditions: list[str] = field(default_factory=list)
    description: str = ""

    @classmethod
    def from_dict(cls, name: str, data: Any) -> "PolicySpec":
        if isinstance(data, str):
            return cls(name=name, description=data)
        if not isinstance(data, dict):
            return cls(name=name)
        cond = data.get("condition") or data.get("conditions") or []
        if isinstance(cond, str):
            cond = [cond]
        return cls(
            name=name,
            category=str(data.get("category", "execution")),
            conditions=[str(c) for c in cond],
            description=str(data.get("description", "")),
        )


@dataclass
class CheckObject:
    """Executable check — not a comment."""

    id: str
    purpose: str = ""
    inputs: list[str] = field(default_factory=list)
    expected_state: list[str] = field(default_factory=list)
    validation: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    failure_threshold: int = 1
    retry_count: int = 0
    escalate_to: str = ""
    recovery_path: str = ""
    confidence_score: float = 1.0

    @classmethod
    def from_dict(cls, check_id: str, data: Any) -> "CheckObject":
        if not isinstance(data, dict):
            return cls(id=check_id, purpose=str(data) if data else "")
        return cls(
            id=str(data.get("id", check_id)),
            purpose=str(data.get("purpose", data.get("description", ""))),
            inputs=_list_of(data.get("inputs")),
            expected_state=_list_of(data.get("expected_state")),
            validation=_list_of(data.get("validation") or data.get("validation_function")),
            evidence=_list_of(data.get("evidence") or data.get("evidence_produced")),
            failure_threshold=int(data.get("failure_threshold", 1)),
            retry_count=int(data.get("retry_count", 0)),
            escalate_to=str(data.get("escalate") or data.get("escalation", "")),
            recovery_path=str(data.get("recovery_path") or data.get("recovery", "")),
            confidence_score=float(data.get("confidence_score", 1.0)),
        )


@dataclass
class BalanceObject:
    """Consensus / balance — executable quorum semantics."""

    id: str
    required_validators: int = 0
    total_validators: int = 0
    minimum_agreement: float = 1.0
    conflict_resolution: str = ""
    tie_breaking: str = ""
    priority_rules: list[str] = field(default_factory=list)
    confidence_threshold: float = 0.0
    escalate_to: str = ""
    evidence: list[str] = field(default_factory=list)
    conditions: list[str] = field(default_factory=list)
    operator: str = "AND"

    @classmethod
    def from_dict(cls, balance_id: str, data: Any) -> "BalanceObject":
        if not isinstance(data, dict):
            return cls(id=balance_id)
        rv = data.get("required_validators") or data.get("require_verifiers")
        tv = data.get("total_validators")
        req = data.get("requires")
        if isinstance(req, str) and " of " in req:
            parts = req.replace("verifiers", "").strip().split(" of ")
            if len(parts) == 2:
                rv, tv = int(parts[0]), int(parts[1])
        return cls(
            id=str(data.get("id", balance_id)),
            required_validators=int(rv or 0),
            total_validators=int(tv or 0),
            minimum_agreement=float(data.get("minimum_agreement", 1.0)),
            conflict_resolution=str(data.get("conflict_resolution", "")),
            tie_breaking=str(data.get("tie_breaking", "")),
            priority_rules=_list_of(data.get("priority_rules")),
            confidence_threshold=float(data.get("confidence_threshold", 0.0)),
            escalate_to=str(data.get("escalate") or data.get("escalation_procedure", "")),
            evidence=_list_of(data.get("evidence")),
            conditions=_list_of(data.get("conditions")),
            operator=str(data.get("operator", "AND")).upper(),
        )


# ---------------------------------------------------------------------------
# Recovery and audit subsystems
# ---------------------------------------------------------------------------


@dataclass
class RetryPolicy:
    strategy: str = "immediate"  # immediate | delayed | exponential | adaptive
    max_attempts: int = 3
    delay_seconds: float = 0.0
    backoff_factor: float = 2.0

    @classmethod
    def from_dict(cls, data: Any) -> "RetryPolicy":
        if not isinstance(data, dict):
            return cls(max_attempts=int(data) if data else 3)
        return cls(
            strategy=str(data.get("strategy", "immediate")),
            max_attempts=int(data.get("max_attempts", data.get("retry", 3))),
            delay_seconds=float(data.get("delay_seconds", 0)),
            backoff_factor=float(data.get("backoff_factor", 2.0)),
        )


@dataclass
class RollbackPolicy:
    target: str = ""
    mode: str = "previous_state"  # previous_state | snapshot | transaction | compensation

    @classmethod
    def from_dict(cls, data: Any) -> "RollbackPolicy":
        if isinstance(data, str):
            return cls(target=data)
        if not isinstance(data, dict):
            return cls()
        return cls(
            target=str(data.get("target") or data.get("rollback", "")),
            mode=str(data.get("mode", "previous_state")),
        )


@dataclass
class RecoverySpec:
    retry: RetryPolicy = field(default_factory=RetryPolicy)
    rollback: RollbackPolicy = field(default_factory=RollbackPolicy)
    alternative_path: str = ""
    backup_tool: str = ""
    backup_agent: str = ""
    offline_mode: bool = False
    escalate_to: str = ""
    human_approval: str = ""

    @classmethod
    def from_dict(cls, data: Any) -> "RecoverySpec":
        if not isinstance(data, dict):
            return cls()
        retry_raw = data.get("retry")
        if isinstance(retry_raw, (int, float)):
            retry_raw = {"max_attempts": int(retry_raw)}
        alt = data.get("alternative_path") or data.get("alternative") or {}
        if isinstance(alt, dict):
            alt_path = str(alt.get("secondary_process", ""))
            backup_tool = str(alt.get("backup_tool", ""))
            backup_agent = str(alt.get("backup_agent", ""))
            offline = bool(alt.get("offline_mode", False))
        else:
            alt_path, backup_tool, backup_agent, offline = str(alt), "", "", False
        esc = data.get("escalation") or data.get("escalate") or {}
        if isinstance(esc, dict):
            escalate = str(esc.get("supervisor_agent") or esc.get("emergency_policy") or "")
            human = str(esc.get("human_approval", ""))
        else:
            escalate, human = str(esc or data.get("escalate", "")), ""
        return cls(
            retry=RetryPolicy.from_dict(retry_raw or {}),
            rollback=RollbackPolicy.from_dict(data.get("rollback") or {}),
            alternative_path=alt_path,
            backup_tool=backup_tool,
            backup_agent=backup_agent,
            offline_mode=offline,
            escalate_to=escalate,
            human_approval=human,
        )


@dataclass
class AuditRequirements:
    hash: bool = True
    timestamp: bool = True
    signature: bool = False
    event_stream: bool = True
    state_history: bool = True
    input_hashes: bool = False
    output_hashes: bool = True
    policy_decisions: bool = True
    verification_evidence: bool = True
    consensus_evidence: bool = True
    resource_usage: bool = False
    compliance_report: bool = False
    immutable_ledger: bool = True

    @classmethod
    def from_dict(cls, data: Any) -> "AuditRequirements":
        if not isinstance(data, dict):
            return cls()
        return cls(
            hash=bool(data.get("hash", True)),
            timestamp=bool(data.get("timestamp", True)),
            signature=bool(data.get("signature", False)),
            event_stream=bool(data.get("event_stream", True)),
            state_history=bool(data.get("state_history", True)),
            input_hashes=bool(data.get("input_hashes", False)),
            output_hashes=bool(data.get("output_hashes", True)),
            policy_decisions=bool(data.get("policy_decisions", True)),
            verification_evidence=bool(data.get("verification_evidence", True)),
            consensus_evidence=bool(data.get("consensus_evidence", True)),
            resource_usage=bool(data.get("resource_usage", False)),
            compliance_report=bool(data.get("compliance_report", False)),
            immutable_ledger=bool(data.get("immutable_ledger", True)),
        )


# ---------------------------------------------------------------------------
# Rich edge and node (complete executable objects)
# ---------------------------------------------------------------------------


@dataclass
class GraphEdge:
    """Directed edge with contract, trust, recovery, and audit semantics."""

    from_node: str
    to_node: str
    relation: str = "depends_on"
    data_contract: list[str] = field(default_factory=list)
    trust_level: str = ""
    preconditions: list[str] = field(default_factory=list)
    postconditions: list[str] = field(default_factory=list)
    verification_required: bool = True
    recovery_strategy: str = ""
    timeout_seconds: float = 0.0
    ordering: str = "sequential"
    parallel_allowed: bool = False
    audit_evidence: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Any) -> "GraphEdge":
        if not isinstance(data, dict):
            raise ValueError("edge must be a mapping")
        return cls(
            from_node=str(data.get("from") or data.get("from_node") or data.get("source") or ""),
            to_node=str(data.get("to") or data.get("to_node") or data.get("destination") or ""),
            relation=str(data.get("relation") or data.get("dependency_type") or "depends_on"),
            data_contract=_list_of(data.get("data_contract")),
            trust_level=str(data.get("trust_level", "")),
            preconditions=_list_of(data.get("preconditions")),
            postconditions=_list_of(data.get("postconditions")),
            verification_required=bool(data.get("verification_required", True)),
            recovery_strategy=str(data.get("recovery_strategy", "")),
            timeout_seconds=float(data.get("timeout_seconds", data.get("timeout", 0))),
            ordering=str(data.get("ordering") or data.get("ordering_rules", "sequential")),
            parallel_allowed=bool(data.get("parallel_allowed") or data.get("parallelization")),
            audit_evidence=_list_of(data.get("audit_evidence")),
        )


@dataclass
class NodeSpec:
    """Complete executable node — identity, lifecycle, verification, recovery, audit."""

    id: str
    name: str = ""
    description: str = ""
    category: str = ""
    phase: str = ""
    owner: str = ""
    version: str = "1.0.0"
    inputs: list[str] = field(default_factory=list)
    outputs: list[str] = field(default_factory=list)
    requires: list[str] = field(default_factory=list)
    required_state: list[str] = field(default_factory=list)
    expected_state: list[str] = field(default_factory=list)
    requires_policies: list[str] = field(default_factory=list)
    security_policies: list[str] = field(default_factory=list)
    check_refs: list[str] = field(default_factory=list)
    balance_ref: str = ""
    executes: list[str] = field(default_factory=list)
    verifies: list[str] = field(default_factory=list)
    recovery: RecoverySpec = field(default_factory=RecoverySpec)
    audit: AuditRequirements = field(default_factory=AuditRequirements)
    metrics: list[str] = field(default_factory=list)
    evidence_produced: list[str] = field(default_factory=list)
    resource_requirements: dict[str, Any] = field(default_factory=dict)
    execution_cost: float = 0.0
    success_criteria: list[str] = field(default_factory=list)
    failure_criteria: list[str] = field(default_factory=list)
    next_nodes: list[str] = field(default_factory=list)
    timeout_seconds: float = 300.0
    state_transitions: dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Any) -> "NodeSpec":
        if not isinstance(data, dict):
            raise ValueError("node must be a mapping")
        body = data.get("node") if isinstance(data.get("node"), dict) else data
        proc = body.get("process") if isinstance(body.get("process"), dict) else body
        node_id = str(
            body.get("id") or body.get("name")
            or (proc.get("id") if isinstance(proc, dict) else "")
            or ""
        )
        if not node_id:
            raise ValueError("node requires id")
        requires = proc.get("requires") if isinstance(proc, dict) else body.get("requires")
        if requires is None:
            requires = body.get("depends_on") or body.get("dependencies", [])
        policies = (
            proc.get("requires_policies") if isinstance(proc, dict)
            else body.get("requires_policies") or body.get("policies", [])
        )
        recovery_raw = (
            proc.get("on_failure") if isinstance(proc, dict)
            else body.get("recovery") or body.get("on_failure")
        )
        audit_raw = proc.get("audit") if isinstance(proc, dict) else body.get("audit")
        return cls(
            id=node_id,
            name=str(body.get("name", node_id)),
            description=str(body.get("description", body.get("responsibility", ""))),
            category=str(body.get("category", "")),
            phase=str(body.get("phase") or (proc.get("phase") if isinstance(proc, dict) else "")),
            owner=str(body.get("owner", "")),
            version=str(body.get("version", "1.0.0")),
            inputs=_list_of(body.get("inputs")),
            outputs=_list_of(
                (proc.get("outputs") if isinstance(proc, dict) else None) or body.get("outputs")
            ),
            requires=_list_of(requires),
            required_state=_list_of(body.get("required_state")),
            expected_state=_list_of(body.get("expected_state")),
            requires_policies=_list_of(policies),
            security_policies=_list_of(body.get("security_policies")),
            check_refs=_list_of(body.get("checks") or body.get("check_refs")),
            balance_ref=str(body.get("balance") or body.get("balance_ref") or ""),
            executes=_list_of(
                (proc.get("executes") if isinstance(proc, dict) else None) or body.get("executes")
            ),
            verifies=_list_of(
                (proc.get("verifies") if isinstance(proc, dict) else None) or body.get("verifies")
            ),
            recovery=RecoverySpec.from_dict(recovery_raw),
            audit=AuditRequirements.from_dict(audit_raw),
            metrics=_list_of(body.get("metrics")),
            evidence_produced=_list_of(body.get("evidence_produced") or body.get("evidence")),
            resource_requirements=dict(body.get("resource_requirements") or {}),
            execution_cost=float(body.get("execution_cost", 0)),
            success_criteria=_list_of(body.get("success_criteria")),
            failure_criteria=_list_of(body.get("failure_criteria")),
            next_nodes=_list_of(body.get("next_nodes")),
            timeout_seconds=float(body.get("timeout_seconds", body.get("timeout", 300))),
            state_transitions=_dict_of(body.get("state_transitions")),
        )


@dataclass
class SystemExecutionSpec:
    """Top-level executable system — governance + graph + checks + balances."""

    title: str = ""
    governance: GovernanceLayer = field(default_factory=GovernanceLayer)
    nodes: dict[str, NodeSpec] = field(default_factory=dict)
    edges: list[GraphEdge] = field(default_factory=list)
    policies: dict[str, PolicySpec] = field(default_factory=dict)
    checks: dict[str, CheckObject] = field(default_factory=dict)
    balances: dict[str, BalanceObject] = field(default_factory=dict)
    verification_pipeline: list[str] = field(default_factory=lambda: list(DEFAULT_VERIFICATION_PIPELINE))
    execution_flow: list[str] = field(default_factory=list)
    modules: dict[str, list[str]] = field(default_factory=dict)

    def ordered_nodes(self) -> list[str]:
        if self.execution_flow:
            return [n for n in self.execution_flow if n in self.nodes]
        deps: dict[str, set[str]] = {n: set() for n in self.nodes}
        for edge in self.edges:
            if edge.to_node in deps and edge.from_node in self.nodes:
                deps[edge.to_node].add(edge.from_node)
        for node in self.nodes.values():
            for req in node.requires:
                if req in deps:
                    deps[node.id].add(req)
        order: list[str] = []
        ready = {n for n, d in deps.items() if not d}
        while ready:
            n = sorted(ready)[0]
            ready.remove(n)
            order.append(n)
            for other, d in deps.items():
                if n in d:
                    d.remove(n)
                    if not d:
                        ready.add(other)
        if len(order) != len(self.nodes):
            order.extend(sorted(n for n in self.nodes if n not in order))
        return order

    def to_legacy_graph(self) -> "ExecutionGraph":
        """Bridge to v1 ExecutionGraph for compatibility."""
        from .graph_schema import (
            AuditSpec,
            ConsensusSpec,
            ExecutionGraph,
            ExecutionNode,
            OnFailureSpec,
            Policy,
            TypedEdge,
            VerificationRelaySpec,
        )

        graph = ExecutionGraph(
            title=self.title,
            verification_relay=VerificationRelaySpec(stages=self.verification_pipeline),
            execution_flow=list(self.execution_flow),
            modules=dict(self.modules),
        )
        for name, p in self.policies.items():
            graph.policies[name] = Policy(
                name=p.name, conditions=p.conditions, description=p.description
            )
        for node in self.nodes.values():
            balance = self.balances.get(node.balance_ref)
            consensus = None
            if balance:
                consensus = ConsensusSpec(
                    name=balance.id,
                    require_verifiers=balance.required_validators,
                    total_verifiers=balance.total_validators,
                    conditions=balance.conditions,
                    operator=balance.operator,
                )
            graph.add_node(
                ExecutionNode(
                    id=node.id,
                    category=node.category,
                    phase=node.phase,
                    requires=list(node.requires),
                    requires_policies=list(node.requires_policies),
                    executes=list(node.executes),
                    verifies=list(node.verifies),
                    outputs=list(node.outputs),
                    on_failure=OnFailureSpec(
                        retry=node.recovery.retry.max_attempts,
                        rollback=node.recovery.rollback.target,
                        escalate=node.recovery.escalate_to,
                    ),
                    audit=AuditSpec(
                        hash=node.audit.hash,
                        timestamp=node.audit.timestamp,
                        signature=node.audit.signature,
                    ),
                    timeout_seconds=node.timeout_seconds,
                    consensus=consensus,
                    metrics=list(node.metrics),
                    description=node.description,
                )
            )
        for edge in self.edges:
            graph.add_edge(
                TypedEdge(from_node=edge.from_node, to_node=edge.to_node, relation=edge.relation)
            )
        return graph
