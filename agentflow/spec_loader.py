"""Load Spec documents for harness/agent commands."""

from __future__ import annotations

from .af_compile import AfBundle, compile_file, registry_from_spec
from .gates import guard_from_spec
from .parser import parse_file
from .schema import Spec


def load_spec(path: str) -> Spec:
    """Load a Spec from ``.af``, TOML (``.toml``), or raw notes (``.txt``)."""
    return load_bundle(path).spec


def load_bundle(path: str) -> AfBundle:
    """Load a compiled bundle: spec, registry, and guard."""
    if path.endswith(".json"):
        raise ValueError(
            "JSON specs are not supported for harness/agent commands; "
            "use TOML (.toml), AgentFlow (.af), or raw notes (.txt). "
            "Example: python -m agentflow parse specs/life_framework.txt -o spec.toml"
        )
    if path.endswith(".af"):
        return compile_file(path)
    if path.endswith(".toml"):
        with open(path, "r", encoding="utf-8") as handle:
            spec = Spec.from_toml(handle.read())
        return AfBundle(
            spec=spec,
            registry=registry_from_spec(spec),
            guard=guard_from_spec(spec),
            source=path,
        )
    spec = parse_file(path)
    return AfBundle(
        spec=spec,
        registry=registry_from_spec(spec),
        guard=guard_from_spec(spec),
        source=path,
    )
