"""Runbook spec format: ordered, typed, executable operational steps.

This is the vertical wedge on top of the generic harness. A *runbook* is a
concrete operational process (deploy, incident response, compliance check)
described as ordered steps with real types (``shell``, ``http``, ``check``,
``set``, ``noop``). It compiles to the existing :class:`~agentflow.schema.Spec`
plus a :class:`~agentflow.registry.ProcessRegistry` of real process functions, so
it runs through the same harness (guards, retries, tracing) and persists to the
run store.

Runbooks are authored in **TOML** (stdlib ``tomllib``). YAML is supported when
``pyyaml`` is installed.
"""

from __future__ import annotations

import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

from .registry import ProcessRegistry
from .runbook_toml import RUNBOOK_MEDIA_TYPE, parse_toml, to_toml
from .schema import Component, Flow, Spec
from .steptypes import STEP_TYPES, build_process


@dataclass
class Step:
    id: str
    type: str
    name: str = ""
    params: dict[str, Any] = field(default_factory=dict)
    depends_on: list[str] = field(default_factory=list)
    continue_on_error: bool = False


@dataclass
class Runbook:
    name: str
    description: str = ""
    steps: list[Step] = field(default_factory=list)

    def validate(self) -> list[str]:
        """Return a list of problems (empty if the runbook is well-formed)."""
        problems: list[str] = []
        seen: set[str] = set()
        for step in self.steps:
            if not step.id:
                problems.append("a step is missing 'id'")
                continue
            if step.id in seen:
                problems.append(f"duplicate step id {step.id!r}")
            seen.add(step.id)
            if step.type not in STEP_TYPES:
                problems.append(
                    f"step {step.id!r}: unknown type {step.type!r} "
                    f"(known: {', '.join(sorted(STEP_TYPES))})"
                )
            for dep in step.depends_on:
                if dep not in {s.id for s in self.steps}:
                    problems.append(f"step {step.id!r}: depends_on unknown step {dep!r}")
        return problems

    def compile(self) -> tuple[Spec, ProcessRegistry]:
        """Build a Spec (components + one flow) and a registry of real processes."""
        problems = self.validate()
        if problems:
            raise ValueError("invalid runbook: " + "; ".join(problems))

        spec = Spec()
        for step in self.steps:
            spec.add_component(
                Component(
                    name=step.id,
                    kind=step.type,
                    responsibility=step.name or step.id,
                    depends_on=list(step.depends_on),
                )
            )
        spec.add_flow(Flow(name=self.name, stages=[s.id for s in self.steps]))

        registry = ProcessRegistry()
        for step in self.steps:
            registry.register(step.id, build_process(step))
        return spec, registry

    def to_toml(self) -> str:
        """Serialize this runbook to TOML."""
        return to_toml(self)


def is_remote_source(source: str) -> bool:
    """Return True when *source* is an HTTP(S) URL."""
    return source.startswith("http://") or source.startswith("https://")


def fetch_text(url: str, *, timeout: int = 30) -> str:
    """Download runbook TOML from a URL (stdlib ``urllib``)."""
    request = urllib.request.Request(
        url,
        headers={"Accept": f"{RUNBOOK_MEDIA_TYPE}, text/plain"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            return resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace") if hasattr(exc, "read") else ""
        detail = body.strip() or str(exc)
        raise ValueError(f"failed to fetch runbook from {url!r}: HTTP {exc.code} {detail}") from exc
    except urllib.error.URLError as exc:
        raise ValueError(f"failed to fetch runbook from {url!r}: {exc.reason}") from exc


def _format_hint(source: str) -> str:
    ext = os.path.splitext(source.rsplit("?", 1)[0])[1].lower() if source else ".toml"
    return ext


def parse_text(text: str, *, source: str = "") -> Runbook:
    """Parse runbook TOML (or YAML when the source name ends in .yaml/.yml)."""
    ext = _format_hint(source)
    if ext == ".json":
        raise ValueError(
            "JSON runbooks are not supported; author runbooks in TOML (.toml) "
            "or YAML (.yaml/.yml with pyyaml installed)"
        )
    if ext in (".yaml", ".yml"):
        try:
            import yaml  # type: ignore
        except ImportError as exc:  # pragma: no cover - depends on environment
            raise ImportError(
                "YAML runbooks require pyyaml (`pip install pyyaml`); "
                "prefer TOML (.toml) for zero-dependency authoring."
            ) from exc
        data = yaml.safe_load(text)
        if not isinstance(data, dict):
            raise ValueError("runbook YAML must be a mapping at the root")
        return from_dict(data)
    data = parse_toml(text)
    return from_dict(data)


def from_dict(data: dict[str, Any]) -> Runbook:
    steps = [
        Step(
            id=raw.get("id", ""),
            type=raw.get("type", "noop"),
            name=raw.get("name", ""),
            params=raw.get("params", {}) or {},
            depends_on=raw.get("depends_on", []) or [],
            continue_on_error=bool(raw.get("continue_on_error", False)),
        )
        for raw in data.get("steps", [])
    ]
    return Runbook(
        name=data.get("name", "runbook"),
        description=data.get("description", ""),
        steps=steps,
    )


def load(source: str, *, timeout: int = 30) -> Runbook:
    """Load a runbook from a local ``.toml`` path or HTTP(S) URL."""
    if is_remote_source(source):
        return parse_text(fetch_text(source, timeout=timeout), source=f"{source}.toml")
    with open(source, "r", encoding="utf-8") as handle:
        return parse_text(handle.read(), source=source)


def load_path(path: str) -> Runbook:
    """Load a runbook from a local filesystem path."""
    with open(path, "r", encoding="utf-8") as handle:
        return parse_text(handle.read(), source=path)
