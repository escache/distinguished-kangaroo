"""Life-framework section planner — directs goals to canonical composite flows.

Maps natural-language goals to life-framework composite flows by section
semantics (initialization, security, memory, incident) rather than bare
token overlap.
"""

from __future__ import annotations

import re
from typing import Callable

from .agent import FlowPlanner, _tokens
from .registry import ProcessRegistry
from .schema import Spec

# Canonical composite flow names authored under life/composites/
LIFE_COMPOSITES: dict[str, list[str]] = {
    "initialization": [
        "init_security_memory_process",
        "init_memory_flow",
        "init_crypto_memory_flow",
    ],
    "security": [
        "security_scan",
        "scan_detect_respond",
    ],
    "memory": [
        "init_memory_flow",
        "init_crypto_memory_flow",
    ],
    "incident": [
        "scan_detect_respond",
        "security_scan",
    ],
    "maintenance": [
        "security_scan",
        "init_security_memory_process",
    ],
}

# Keywords that activate each life-framework section
SECTION_KEYWORDS: dict[str, frozenset[str]] = {
    "initialization": frozenset(
        {"init", "initialize", "bootstrap", "boot", "gateway", "startup", "memory", "buffer"}
    ),
    "security": frozenset(
        {"security", "scan", "analyze", "report", "adjust", "audit", "protect", "verify"}
    ),
    "memory": frozenset(
        {"memory", "buffer", "transfer", "array", "zone", "crypto", "hash", "key"}
    ),
    "incident": frozenset(
        {"incident", "detect", "respond", "update", "alert", "sev", "outage", "failure"}
    ),
    "maintenance": frozenset(
        {"maintenance", "tune", "optimize", "monitor", "health", "routine"}
    ),
}


def _score_sections(goal: str) -> list[tuple[str, int]]:
    tokens = _tokens(goal)
    scored: list[tuple[str, int]] = []
    for section, keywords in SECTION_KEYWORDS.items():
        score = len(tokens & keywords)
        # Whole-word section mention (e.g. "security framework") — not substring traps like "memory" in "memory buffer"
        if re.search(rf"\b{re.escape(section)}\b", goal.lower()):
            score += 2
        if score > 0:
            scored.append((section, score))
    scored.sort(key=lambda item: (-item[1], item[0]))
    return scored


def _flow_by_name(spec: Spec, name: str):
    for flow in spec.flows:
        if flow.name == name:
            return flow
    return None


class LifeSectionPlanner:
    """Direct goals to life-framework composite flows by section semantics."""

    def __init__(self, fallback: Callable[[], FlowPlanner] | None = None) -> None:
        self._fallback = fallback or FlowPlanner

    def plan(self, goal: str, spec: Spec, registry: ProcessRegistry) -> list[str]:
        sections = _score_sections(goal)
        if sections:
            for section, _score in sections:
                for flow_name in LIFE_COMPOSITES.get(section, []):
                    flow = _flow_by_name(spec, flow_name)
                    if flow is not None:
                        return list(flow.stages)
        return self._fallback().plan(goal, spec, registry)


def life_section_for_goal(goal: str) -> str | None:
    """Return the best-matching life-framework section for a goal, if any."""
    sections = _score_sections(goal)
    return sections[0][0] if sections else None
