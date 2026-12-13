"""agentflow: turn architecture notes into agent-ready specs and run them.

Pipeline:
    raw notes --(parser)--> Spec --(orchestrator + agents)--> verified outputs
"""

from .config import Config, load_config, find_project_root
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
from .llm import ChatClient, LLMConfig, LLMError, chat_completer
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
    PolicyAwarePlanner,
    PolicyBlockedError,
)
from .nsv import (
    NSVDefinitions,
    PrimitiveNSV,
    CompoundNSV,
    ports_compatible,
)
from .runbook import Runbook, Step, load as load_runbook, from_dict as runbook_from_dict
from .runstore import RunStore
from .runner import RunbookRunner, RunRecord, HarnessRunner
from .steptypes import STEP_TYPES, build_process
from .dashboard import render_html, write_html, serve as serve_dashboard
from .file_semantics import (
    bootstrap_characterization,
    SemanticContext,
    SpecIdentifier,
    Outcome,
    format_header_block,
)
from .characterization import CharacterizationAgent, run_characterization_cli

__all__ = [
    "Component",
    "Flow",
    "Spec",
    "parse_text",
    "parse_file",
    "Agent",
    "EchoAgent",
    "LLMAgent",
    "ChatClient",
    "LLMConfig",
    "LLMError",
    "chat_completer",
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
    "PolicyAwarePlanner",
    "PolicyBlockedError",
    # nsv (modular primitives + composable compounds)
    "NSVDefinitions",
    "PrimitiveNSV",
    "CompoundNSV",
    "ports_compatible",
    # runbook wedge
    "Runbook",
    "Step",
    "load_runbook",
    "runbook_from_dict",
    "RunStore",
    "RunbookRunner",
    "RunRecord",
    "HarnessRunner",
    "STEP_TYPES",
    "build_process",
    "render_html",
    "write_html",
    "serve_dashboard",
    "bootstrap_characterization",
    "SemanticContext",
    "SpecIdentifier",
    "Outcome",
    "format_header_block",
    "CharacterizationAgent",
    "run_characterization_cli",
    "Config",
    "load_config",
    "find_project_root",
]

__version__ = "0.1.0"
