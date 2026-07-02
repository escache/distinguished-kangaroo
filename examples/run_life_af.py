#!/usr/bin/env python3
"""Run life-framework composites as directing semantic definitions.

Demonstrates the intended architecture:
  life_framework.txt (structure) → life/*.af (semantics) → harness → ledger

Usage:
    python3 examples/run_life_af.py
    python3 examples/run_life_af.py --flow security_scan
    python3 examples/run_life_af.py --goal "scan analyze and report security"
"""

from __future__ import annotations

import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from agentflow.af_compile import compile_file
from agentflow.context import RunContext
from agentflow.harness import Harness
from agentflow.life_planner import LifeSectionPlanner, life_section_for_goal
from agentflow.agent import HarnessAgent
from agentflow.runner import HarnessRunner
from agentflow.runstore import RunStore


COMPOSITES = {
    "security_scan": "life/composites/security_scan.af",
    "init_security_memory_process": "life/composites/init_security_memory_process.af",
    "scan_detect_respond": "life/composites/scan_detect_respond.af",
    "init_memory_flow": "life/composites/init_memory_flow.af",
}


def run_composite(name: str, *, persist: bool = True) -> bool:
    path = os.path.join(ROOT, COMPOSITES[name])
    bundle = compile_file(path)
    harness = Harness(bundle.spec, registry=bundle.registry, guard=bundle.guard)
    ctx = RunContext()

    if persist:
        store = RunStore(os.path.join(ROOT, "data", "runs.db"))
        record = HarnessRunner(store=store).run_flow(
            harness,
            name,
            run_type="life",
            source=path,
            ctx=ctx,
        )
        store.close()
        print(f"[{record.status}] {name}: {record.summary}")
        return record.passed

    report = harness.run_flow(name, ctx)
    print(report.summary)
    return report.passed


def run_goal(goal: str) -> bool:
    # Load all composites into one spec by compiling each and merging is complex;
    # instead compile security_scan as the default rich spec for planner demo.
    path = os.path.join(ROOT, COMPOSITES["security_scan"])
    bundle = compile_file(path)
    # Also load init composite stages into planner by compiling init file separately
    init_path = os.path.join(ROOT, COMPOSITES["init_security_memory_process"])
    init_bundle = compile_file(init_path)
    # Merge flows from init into spec for planner selection
    for flow in init_bundle.spec.flows:
        if not any(f.name == flow.name for f in bundle.spec.flows):
            bundle.spec.flows.append(flow)

    section = life_section_for_goal(goal)
    print(f"Goal: {goal!r}")
    if section:
        print(f"Life section: {section}")

    agent = HarnessAgent(
        Harness(bundle.spec, registry=bundle.registry, guard=bundle.guard),
        planner=LifeSectionPlanner(),
    )
    achieved = agent.achieve(goal)
    print(f"Plan: {' -> '.join(achieved.plan)}")
    print(achieved.summary)
    return achieved.achieved


def main() -> int:
    parser = argparse.ArgumentParser(description="Run life-framework .af composites")
    parser.add_argument("--flow", choices=list(COMPOSITES), help="Run one composite")
    parser.add_argument("--goal", help="Plan and run via LifeSectionPlanner")
    parser.add_argument("--all", action="store_true", help="Run every composite")
    parser.add_argument("--no-persist", action="store_true")
    args = parser.parse_args()

    if args.goal:
        return 0 if run_goal(args.goal) else 2
    if args.flow:
        return 0 if run_composite(args.flow, persist=not args.no_persist) else 2
    if args.all:
        ok = all(run_composite(name, persist=not args.no_persist) for name in COMPOSITES)
        return 0 if ok else 2

    print("Life-framework composites (directing semantic definitions):\n")
    for name, rel in COMPOSITES.items():
        print(f"  {name:30} {rel}")
    print("\nRunning security_scan composite...\n")
    return 0 if run_composite("security_scan", persist=not args.no_persist) else 2


if __name__ == "__main__":
    raise SystemExit(main())
