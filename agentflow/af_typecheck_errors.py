"""Typecheck error values for AgentFlow."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TypecheckError:
    message: str
    span: str

    def __str__(self) -> str:
        return f"{self.span}: {self.message}" if self.span else self.message
