"""Node State Variables (NSVs): modular primitives + composable compounds.

The parser recovers node names like ``BEGIN_GATEWAY_ZERO_TRANSFER`` as a single,
opaque component. This module adds the missing layer: treat each segment as an
individually-defined **primitive NSV** with a typed I/O *link wrapper*
(``in_type -> out_type``), and declare **compound NSVs** explicitly in a
*definition* as an ordered composition of those primitives.

Two things fall out of that:

* **Modularity / reuse** -- the same ``TRANSFER`` primitive is defined once and
  reused by every compound that contains it, instead of every compound being a
  unique blob.
* **Compatibility** -- because every NSV exposes a typed input port and output
  port, one NSV's output can be checked against another's input. That is what
  lets a compound be "accepted by" (chained into) another *compatible* NSV.

Pre-built compounds live **alongside** the primitives: :meth:`NSVDefinitions.
build_registry` registers a runnable process for every primitive *and* every
compound, and :meth:`NSVDefinitions.to_spec` turns each compound into a flow over
its primitives so the existing :class:`~agentflow.harness.Harness` can execute it
with tracing/guards/retries.

Definitions are loaded from a declarative file (TOML or JSON), e.g.::

    [primitives.BEGIN]
    in = "void"
    out = "session"

    [compounds.BEGIN_GATEWAY_ZERO_TRANSFER]
    steps = ["BEGIN", "GATEWAY", "ZERO", "TRANSFER"]

A compound with no explicit ``steps`` is auto-decomposed by splitting its
UPPER_SNAKE name on ``_`` (each segment must be a defined primitive).
"""

from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass, field
from typing import Any

from .context import ProcessResult, RunContext
from .registry import ProcessFn, ProcessRegistry
from .schema import Component, Flow, Spec

# Port types that relax compatibility. ``void`` means "no input/output value"
# (a source or a sink); ``any`` accepts/produces any type.
VOID = "void"
ANY = "any"


def ports_compatible(producer_out: str, consumer_in: str) -> bool:
    """Return True if a value of type ``producer_out`` can feed ``consumer_in``.

    ``any`` matches anything on either side. ``void`` only matches ``void`` (a
    sink consumes nothing; feeding it a real value is a mismatch), except that a
    consumer declaring ``any`` still accepts a ``void`` producer.
    """
    if consumer_in == ANY or producer_out == ANY:
        return True
    return producer_out == consumer_in


@dataclass(frozen=True)
class PrimitiveNSV:
    """An atomic NSV with a typed I/O link wrapper.

    Attributes:
        name: Canonical UPPER token (e.g. ``GATEWAY``).
        in_type: Input port type. ``void`` for a source with no input.
        out_type: Output port type. ``void`` for a sink with no output.
        kind: Coarse category (defaults to ``primitive``).
        responsibility: Human-readable description.
    """

    name: str
    in_type: str = ANY
    out_type: str = ANY
    kind: str = "primitive"
    responsibility: str = ""

    @property
    def in_port(self) -> str:
        return self.in_type

    @property
    def out_port(self) -> str:
        return self.out_type

    def process(self) -> ProcessFn:
        """Build the process function (the I/O link wrapper) for this primitive.

        At runtime it reads the upstream payload from ``ctx`` (key ``nsv.last``),
        validates the incoming port type when an upstream value is present, then
        publishes its own typed output so the next NSV can consume it.
        """
        name, in_type, out_type, kind = self.name, self.in_type, self.out_type, self.kind

        def process(ctx: RunContext) -> ProcessResult:
            logs = [f"executing {name} ({kind}) [{in_type} -> {out_type}]"]
            upstream = ctx.get("nsv.last")
            if in_type != VOID and isinstance(upstream, dict) and "type" in upstream:
                if not ports_compatible(upstream["type"], in_type):
                    return ProcessResult(
                        action=name,
                        ok=False,
                        error=(
                            f"port mismatch: upstream produces {upstream['type']!r} "
                            f"but {name} consumes {in_type!r}"
                        ),
                        logs=logs,
                    )
                logs.append(f"consumed {upstream['type']!r} from {upstream.get('from', '?')}")
            elif in_type == VOID:
                logs.append("source: no input required")
            else:
                logs.append("entry: no upstream value present")

            payload = {
                "type": out_type,
                "value": f"{name}:ok",
                "from": name,
            }
            ctx.set(f"{name}.out", payload)
            if out_type != VOID:
                ctx.set("nsv.last", payload)
            return ProcessResult(
                action=name,
                ok=True,
                output={"action": name, "kind": kind, "in": in_type, "out": out_type},
                logs=logs,
            )

        process.__name__ = _slug(name)
        process.__doc__ = self.responsibility or f"Primitive NSV {name} ({in_type} -> {out_type})"
        return process


@dataclass(frozen=True)
class CompoundNSV:
    """A compound NSV defined as an ordered composition of primitives."""

    name: str
    steps: tuple[str, ...]
    responsibility: str = ""
    kind: str = "compound"


def _slug(name: str) -> str:
    import re

    slug = re.sub(r"[^0-9a-zA-Z]+", "_", name).strip("_").lower() or "nsv"
    if slug[0].isdigit():
        slug = f"n_{slug}"
    return slug


@dataclass
class NSVDefinitions:
    """A registry of primitive and compound NSV definitions."""

    primitives: dict[str, PrimitiveNSV] = field(default_factory=dict)
    compounds: dict[str, CompoundNSV] = field(default_factory=dict)

    # -- construction ------------------------------------------------------- #
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "NSVDefinitions":
        defs = cls()
        for name, raw in (data.get("primitives") or {}).items():
            raw = raw or {}
            defs.primitives[name] = PrimitiveNSV(
                name=name,
                in_type=str(raw.get("in", ANY)),
                out_type=str(raw.get("out", ANY)),
                kind=str(raw.get("kind", "primitive")),
                responsibility=str(raw.get("responsibility", "")),
            )
        for name, raw in (data.get("compounds") or {}).items():
            raw = raw or {}
            steps = raw.get("steps")
            if not steps:
                # Auto-decompose the UPPER_SNAKE name into primitive segments.
                steps = [s for s in name.split("_") if s]
            defs.compounds[name] = CompoundNSV(
                name=name,
                steps=tuple(steps),
                responsibility=str(raw.get("responsibility", "")),
                kind=str(raw.get("kind", "compound")),
            )
        return defs

    @classmethod
    def from_toml(cls, text: str) -> "NSVDefinitions":
        return cls.from_dict(tomllib.loads(text))

    @classmethod
    def from_json(cls, text: str) -> "NSVDefinitions":
        return cls.from_dict(json.loads(text))

    @classmethod
    def load(cls, path: str) -> "NSVDefinitions":
        with open(path, "r", encoding="utf-8") as handle:
            text = handle.read()
        if path.endswith(".json"):
            return cls.from_json(text)
        return cls.from_toml(text)

    # -- queries ------------------------------------------------------------ #
    def names(self) -> list[str]:
        return sorted([*self.primitives, *self.compounds])

    def is_primitive(self, name: str) -> bool:
        return name in self.primitives

    def is_compound(self, name: str) -> bool:
        return name in self.compounds

    def decompose(self, name: str) -> list[str]:
        """Return the ordered primitive sequence for ``name``.

        A primitive decomposes to itself; a compound to its steps (recursively,
        in case a compound references another compound).
        """
        if name in self.primitives:
            return [name]
        if name in self.compounds:
            out: list[str] = []
            for step in self.compounds[name].steps:
                out.extend(self.decompose(step))
            return out
        raise KeyError(f"unknown NSV {name!r}")

    def ports_of(self, name: str) -> tuple[str, str]:
        """Return the ``(in_type, out_type)`` ports of a primitive or compound.

        A compound's input port is the input of its first primitive; its output
        port is the output of its last primitive.
        """
        if name in self.primitives:
            prim = self.primitives[name]
            return (prim.in_type, prim.out_type)
        sequence = self.decompose(name)
        first = self.primitives[sequence[0]]
        last = self.primitives[sequence[-1]]
        return (first.in_type, last.out_type)

    def compatible(self, producer: str, consumer: str) -> bool:
        """Return True if ``producer``'s output can feed ``consumer``'s input.

        This is the rule behind "accepted by other compatible NSVs": any two
        NSVs (primitive or compound) chain only when their facing ports match.
        """
        _, producer_out = self.ports_of(producer)
        consumer_in, _ = self.ports_of(consumer)
        return ports_compatible(producer_out, consumer_in)

    def compatible_consumers(self, producer: str) -> list[str]:
        """All NSVs that can accept ``producer``'s output (sorted)."""
        return sorted(
            name
            for name in self.names()
            if name != producer and self.compatible(producer, name)
        )

    # -- validation --------------------------------------------------------- #
    def validate(self) -> list[str]:
        """Return a list of problems; empty means the definitions are sound."""
        problems: list[str] = []
        for prim in self.primitives.values():
            if not prim.name.isupper():
                problems.append(f"primitive {prim.name!r} should be UPPER_CASE")
        for name in self.compounds:
            if name in self.primitives:
                problems.append(
                    f"name collision: {name!r} is defined as both a primitive and a compound"
                )
        for compound in self.compounds.values():
            sequence = list(compound.steps)
            if not sequence:
                problems.append(f"compound {compound.name!r} has no steps")
                continue
            # Every step must resolve to known primitives.
            try:
                resolved = self.decompose(compound.name)
            except KeyError as exc:
                problems.append(f"compound {compound.name!r} references unknown NSV: {exc}")
                continue
            unknown = [s for s in resolved if s not in self.primitives]
            if unknown:
                problems.append(
                    f"compound {compound.name!r} references undefined primitives: "
                    f"{', '.join(unknown)}"
                )
                continue
            # Adjacent ports must be compatible.
            for src, dst in zip(resolved, resolved[1:]):
                out_t = self.primitives[src].out_type
                in_t = self.primitives[dst].in_type
                if in_t == VOID and out_t != VOID:
                    problems.append(
                        f"compound {compound.name!r}: {src} -> {dst} feeds a value "
                        f"into a sink ({in_t!r})"
                    )
                elif not ports_compatible(out_t, in_t):
                    problems.append(
                        f"compound {compound.name!r}: {src} ({out_t!r}) is incompatible "
                        f"with {dst} ({in_t!r})"
                    )
        return problems

    # -- execution surface -------------------------------------------------- #
    def _compound_process(self, name: str) -> ProcessFn:
        sequence = self.decompose(name)
        prims = [self.primitives[s] for s in sequence]

        def process(ctx: RunContext) -> ProcessResult:
            logs = [f"compound {name}: {' -> '.join(sequence)}"]
            current_type = VOID
            for prim in prims:
                if prim.in_type != VOID and not ports_compatible(current_type, prim.in_type):
                    return ProcessResult(
                        action=name,
                        ok=False,
                        error=(
                            f"port mismatch at {prim.name}: have {current_type!r}, "
                            f"need {prim.in_type!r}"
                        ),
                        logs=logs,
                    )
                logs.append(f"  {prim.name}: {prim.in_type} -> {prim.out_type}")
                ctx.set(f"{name}.{prim.name}.done", True)
                current_type = prim.out_type
            return ProcessResult(
                action=name,
                ok=True,
                output={
                    "action": name,
                    "kind": "compound",
                    "steps": sequence,
                    "in": prims[0].in_type,
                    "out": current_type,
                },
                logs=logs,
            )

        process.__name__ = _slug(name)
        process.__doc__ = (
            self.compounds[name].responsibility
            or f"Compound NSV {name}: {' -> '.join(sequence)}"
        )
        return process

    def build_registry(self) -> ProcessRegistry:
        """Register a process for every primitive AND every compound.

        Compounds live alongside primitives so either granularity is runnable.
        """
        registry = ProcessRegistry()
        for prim in self.primitives.values():
            registry.register(prim.name, prim.process())
        for name in self.compounds:
            registry.register(name, self._compound_process(name))
        return registry

    def to_spec(self) -> Spec:
        """Build a :class:`Spec` so compounds run as flows over their primitives.

        Each primitive and compound becomes a component; each compound also
        becomes a flow whose stages are its decomposed primitive names.
        """
        spec = Spec()
        for prim in self.primitives.values():
            spec.add_component(
                Component(
                    name=prim.name,
                    kind=prim.kind,
                    responsibility=prim.responsibility or prim.name,
                )
            )
        for idx, (name, compound) in enumerate(sorted(self.compounds.items()), start=1):
            sequence = self.decompose(name)
            spec.add_component(
                Component(
                    name=name,
                    kind=compound.kind,
                    responsibility=compound.responsibility or name,
                    depends_on=list(sequence),
                )
            )
            spec.add_flow(Flow(name=name, stages=sequence, source_line=idx))
        return spec
