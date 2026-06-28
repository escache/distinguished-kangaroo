"""agentflow: turn architecture notes into agent-ready specs and run them.

Pipeline:
    raw notes --(parser)--> Spec --(orchestrator + agents)--> verified outputs
"""

from .schema import Component, Flow, Spec
from .parser import parse_text, parse_file
from .agents import Agent, EchoAgent, LLMAgent, AgentResult, NodeTask, Verifier
from .orchestrator import Orchestrator, FlowRunReport, DagRunReport, StageReport
from .analysis import (
    CycleError,
    LintReport,
    lint,
    topological_order,
    find_cycles,
    dependency_graph,
)
from .exporters import to_agents_md, to_markdown, to_mermaid
from .context import RunContext, ProcessResult
from .registry import ProcessRegistry, ProcessFn
from .scaffold import build_catalog, generate_registry, write_package, CatalogEntry
from .tracing import Tracer, Event
from .harness import Harness, HarnessReport, ActionOutcome
from .agent import (
    HarnessAgent,
    AgentRunReport,
    Tool,
    toolbox,
    FlowPlanner,
    DagPlanner,
    LLMPlanner,
)

__all__ = [
    "Component",
    "Flow",
    "Spec",
    "parse_text",
    "parse_file",
    "Agent",
    "EchoAgent",
    "LLMAgent",
    "AgentResult",
    "NodeTask",
    "Verifier",
    "Orchestrator",
    "FlowRunReport",
    "DagRunReport",
    "StageReport",
    "CycleError",
    "LintReport",
    "lint",
    "topological_order",
    "find_cycles",
    "dependency_graph",
    "to_agents_md",
    "to_markdown",
    "to_mermaid",
    # harness framework
    "RunContext",
    "ProcessResult",
    "ProcessRegistry",
    "ProcessFn",
    "build_catalog",
    "generate_registry",
    "write_package",
    "CatalogEntry",
    "Tracer",
    "Event",
    "Harness",
    "HarnessReport",
    "ActionOutcome",
    "HarnessAgent",
    "AgentRunReport",
    "Tool",
    "toolbox",
    "FlowPlanner",
    "DagPlanner",
    "LLMPlanner",
]

__version__ = "0.1.0"
