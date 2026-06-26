"""Parse loose architecture notes into a structured :class:`Spec`.

The parser understands two shapes that show up in this kind of document:

1. **Hierarchical trees** -- lines drawn with ``|`` ``+--`` ``\\--`` characters
   that name components, e.g. ``BUFFER_VERIFY_SEQUENCE (Line 4)``.
2. **Data-flow mappings** -- arrow chains that connect stages, written either
   inline (``INIT -> SECURITY -> MEMORY -> PROCESS``) or across two lines using
   a ``\\--> TARGET`` continuation under a source component.

From these we recover components (with derived ``kind`` and ``verify`` checks)
and flows (ordered stage pipelines). The output is deterministic so it can be
diffed and committed.
"""

from __future__ import annotations

import re

from .schema import Component, Flow, Spec

# An UPPER_SNAKE identifier with at least two segments. Allows digits and the
# occasional lowercase letter inside a segment (e.g. NODE_K2j_MEMORY).
COMPONENT_RE = re.compile(r"\b[A-Z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+\b")

# Arrow glyphs used in the document, normalised to a single token before parsing.
_ARROW_VARIANTS = ("\u2500\u2500>", "\u2500\u2500\u2500>", "-->", "\u2192")
# Box-drawing "continuation" arrows that hang a target under a source line.
_CONTINUATION_ARROWS = ("\u2500\u2500>", "\u2500\u2500\u2500>", "-->")
_ARROW = "\u2192"  # ->
_CONT = "\x00CONT\x00"  # internal sentinel for continuation arrows

# Drawing characters to strip when isolating a flow-stage label.
_TREE_CHARS = re.compile(r"[\u2500\u2502\u251c\u2514\u2534\u250c\u2510>\-]+")

# A capitalised word stage used in conceptual flows (e.g. "Execute", "MEMORY").
_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]*")

# Trailing "(Line 42)" annotations.
_LINE_ANNOT = re.compile(r"\(Line\s+(\d+)\)")


def _kind_of(name: str) -> str:
    """Derive a coarse category from the first segment of a component name."""
    head = name.split("_", 1)[0].lower()
    return head or "generic"


def _humanize(name: str) -> str:
    """Turn ``BUFFER_VERIFY_SEQUENCE`` into a readable responsibility line."""
    words = [w for w in name.replace("_", " ").split() if w]
    return " ".join(w.capitalize() if w.isupper() else w for w in words)


def _verify_for(name: str, kind: str) -> list[str]:
    """Generate default, contract-style verification checks for a component.

    These are deliberately generic but actionable -- they give an agent (or a
    reviewer) a concrete acceptance bar instead of an empty checklist. Specific
    kinds get extra, kind-appropriate checks.
    """
    checks = [
        f"`{name}` exists and exposes a documented, typed interface.",
        f"`{name}` has at least one unit test covering its happy path.",
    ]
    kind_checks = {
        "verify": "Rejects malformed/invalid input with a clear error.",
        "security": "Secrets are never logged; failures fail closed.",
        "key": "Key material is zeroized after use and never persisted in plaintext.",
        "cipher": "Round-trip encrypt/decrypt restores the original bytes.",
        "hash": "Output is deterministic and collision-checked against fixtures.",
        "buffer": "Bounds are enforced; overflow raises instead of corrupting.",
        "error": "Error path is exercised by a dedicated failure test.",
        "transfer": "Partial/interrupted transfers are retried or rolled back.",
        "gateway": "Timeouts and backpressure are handled explicitly.",
        "state": "State transitions are validated against an allowed set.",
        "sync": "Concurrent access is race-free under a stress test.",
        "process": "Idempotent where re-run; side effects are documented.",
    }
    extra = kind_checks.get(kind)
    if extra:
        checks.append(extra)
    return checks


def _normalize_arrows(line: str) -> str:
    out = line
    for variant in _ARROW_VARIANTS:
        out = out.replace(variant, _ARROW)
    return out


def _stage_label(part: str) -> str | None:
    """Extract a single stage label from one arrow-delimited segment."""
    match = COMPONENT_RE.search(part)
    if match:
        return match.group(0)
    cleaned = _TREE_CHARS.sub(" ", part).strip()
    if not cleaned:
        return None
    word = _WORD_RE.search(cleaned)
    return word.group(0) if word else None


def parse_text(text: str) -> Spec:
    """Parse raw document text into a :class:`Spec`."""
    spec = Spec()
    last_component: str | None = None
    flow_counter = 0

    for lineno, raw in enumerate(text.splitlines(), start=1):
        if not raw.strip():
            continue

        # Replace box-drawing continuation arrows with a sentinel first, so we
        # can still distinguish them from native conceptual arrows ("->"), which
        # we keep as the canonical _ARROW token.
        work = raw
        for variant in _CONTINUATION_ARROWS:
            work = work.replace(variant, _CONT)
        line = work.replace("\u2192", _ARROW)
        line_annots = [int(m) for m in _LINE_ANNOT.findall(raw)]
        component_tokens = COMPONENT_RE.findall(line)

        # Register every component identifier seen on this line.
        for token in component_tokens:
            kind = _kind_of(token)
            spec.add_component(
                Component(
                    name=token,
                    kind=kind,
                    responsibility=_humanize(token),
                    verify=_verify_for(token, kind),
                    source_lines=line_annots or [lineno],
                )
            )

        if _CONT in line:
            # Continuation line ("\--> ...") that hangs under a source on a
            # previous line. The payload after the last continuation arrow is
            # either a single target component or its own conceptual chain.
            payload = line.split(_CONT)[-1]
            if _ARROW in payload:
                # e.g. "\--> INIT -> SECURITY -> MEMORY -> PROCESS"
                stages = _dedupe_consecutive(
                    [lbl for part in payload.split(_ARROW) if (lbl := _stage_label(part))]
                )
                if len(stages) >= 2:
                    flow_counter = _emit_flow(spec, stages, lineno, flow_counter)
                    last_component = stages[-1]
            else:
                # Single target; require a real component id to avoid noise
                # like "[BACK TO INIT]".
                match = COMPONENT_RE.search(payload)
                target = match.group(0) if match else None
                if target and last_component and last_component != target:
                    flow_counter = _emit_flow(
                        spec, [last_component, target], lineno, flow_counter
                    )
                    last_component = target  # chain multi-line "\-->" sequences
                elif target:
                    last_component = target
        elif _ARROW in line:
            # Native conceptual chain, e.g. "INIT -> SECURITY -> MEMORY".
            stages = _dedupe_consecutive(
                [lbl for part in line.split(_ARROW) if (lbl := _stage_label(part))]
            )
            if len(stages) >= 2:
                flow_counter = _emit_flow(spec, stages, lineno, flow_counter)
        elif component_tokens:
            # Plain (non-arrow) line: remember the last component so a following
            # "\--> TARGET" continuation line can attach to it.
            last_component = component_tokens[-1]

    return spec


def _emit_flow(spec: Spec, stages: list[str], lineno: int, counter: int) -> int:
    counter += 1
    spec.add_flow(Flow(name=f"flow_{counter:03d}", stages=stages, source_line=lineno))
    _wire_edges(spec, stages)
    return counter


def _wire_edges(spec: Spec, stages: list[str]) -> None:
    """Record inputs/outputs/depends_on for components that appear in a flow."""
    for src, dst in zip(stages, stages[1:]):
        src_comp = spec.components.get(src)
        dst_comp = spec.components.get(dst)
        if src_comp and dst not in src_comp.outputs:
            src_comp.outputs.append(dst)
        if dst_comp:
            if src not in dst_comp.inputs:
                dst_comp.inputs.append(src)
            if src not in dst_comp.depends_on:
                dst_comp.depends_on.append(src)


def _dedupe_consecutive(stages: list[str]) -> list[str]:
    out: list[str] = []
    for stage in stages:
        if not out or out[-1] != stage:
            out.append(stage)
    return out


def parse_file(path: str) -> Spec:
    with open(path, "r", encoding="utf-8") as handle:
        return parse_text(handle.read())
