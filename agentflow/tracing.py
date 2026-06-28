"""Lightweight structured tracing for harness/agent runs.

A :class:`Tracer` records ordered :class:`Event` objects (action start, retry,
pass, fail, skip, plan, …). It can render a human timeline or serialize to JSON
for dashboards/CI. Observability is part of what makes a harness trustworthy.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field


@dataclass
class Event:
    seq: int
    kind: str  # e.g. "plan", "action_start", "action_pass", "action_fail", "skip"
    action: str = ""
    status: str = ""
    attempt: int = 0
    detail: str = ""

    def to_dict(self) -> dict:
        return {
            "seq": self.seq,
            "kind": self.kind,
            "action": self.action,
            "status": self.status,
            "attempt": self.attempt,
            "detail": self.detail,
        }


class Tracer:
    def __init__(self) -> None:
        self.events: list[Event] = []

    def emit(
        self,
        kind: str,
        action: str = "",
        status: str = "",
        attempt: int = 0,
        detail: str = "",
    ) -> Event:
        event = Event(
            seq=len(self.events),
            kind=kind,
            action=action,
            status=status,
            attempt=attempt,
            detail=detail,
        )
        self.events.append(event)
        return event

    def timeline(self) -> str:
        lines: list[str] = []
        for event in self.events:
            bits = [f"{event.seq:>3}", event.kind]
            if event.action:
                bits.append(event.action)
            if event.attempt:
                bits.append(f"attempt={event.attempt}")
            if event.status:
                bits.append(f"[{event.status}]")
            if event.detail:
                bits.append(f"- {event.detail}")
            lines.append(" ".join(bits))
        return "\n".join(lines)

    def to_dict(self) -> dict:
        return {"events": [e.to_dict() for e in self.events]}

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)
