"""agentflow: turn architecture notes into agent-ready specs and run them.

Pipeline:
    raw notes --(parser)--> Spec --(orchestrator + agents)--> verified outputs
"""

from .schema import Component, Flow, Spec
from .parser import parse_text, parse_file
from .agents import Agent, EchoAgent, AgentResult, NodeTask, Verifier
from .orchestrator import Orchestrator, FlowRunReport, StageReport

__all__ = [
    "Component",
    "Flow",
    "Spec",
    "parse_text",
    "parse_file",
    "Agent",
    "EchoAgent",
    "AgentResult",
    "NodeTask",
    "Verifier",
    "Orchestrator",
    "FlowRunReport",
    "StageReport",
]

__version__ = "0.1.0"
