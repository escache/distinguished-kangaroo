"""Load Spec documents for harness/agent commands."""

from __future__ import annotations

from .parser import parse_file
from .schema import Spec


def load_spec(path: str) -> Spec:
    """Load a Spec from notes (.txt), TOML (.toml), or reject legacy JSON."""
    if path.endswith(".json"):
        raise ValueError(
            "JSON specs are not supported for harness/agent commands; "
            "use TOML (.toml) or raw notes (.txt). "
            "Example: python -m agentflow parse specs/life_framework.txt -o spec.toml"
        )
    if path.endswith(".toml"):
        with open(path, "r", encoding="utf-8") as handle:
            return Spec.from_toml(handle.read())
    return parse_file(path)
