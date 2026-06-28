"""A registry mapping every action name to a callable process function.

A *process function* has the signature ``(RunContext) -> ProcessResult``. The
registry resolves the many spellings an action can appear under in the source
notes (e.g. ``AUDIT`` / ``Audit`` / ``Audits``) to a single canonical process via
aliases, so there is exactly one implementation per real action.
"""

from __future__ import annotations

from typing import Callable

from .context import ProcessResult, RunContext

ProcessFn = Callable[[RunContext], ProcessResult]


class ProcessRegistry:
    """Maps canonical action names (and their aliases) to process functions."""

    def __init__(self) -> None:
        self._fns: dict[str, ProcessFn] = {}
        self._aliases: dict[str, str] = {}

    def register(
        self,
        name: str,
        fn: ProcessFn,
        aliases: tuple[str, ...] | list[str] = (),
        override: bool = False,
    ) -> None:
        if name in self._fns and not override:
            raise KeyError(f"process {name!r} already registered")
        self._fns[name] = fn
        # The canonical name always resolves to itself.
        self._aliases[name] = name
        for alias in aliases:
            self._aliases[alias] = name

    def canonical(self, name: str) -> str:
        """Resolve any spelling to its canonical action name (or itself)."""
        return self._aliases.get(name, name)

    def has(self, name: str) -> bool:
        return self.canonical(name) in self._fns

    def get(self, name: str) -> ProcessFn:
        key = self.canonical(name)
        if key not in self._fns:
            raise KeyError(f"no process registered for {name!r}")
        return self._fns[key]

    def names(self) -> list[str]:
        return sorted(self._fns)

    def aliases_of(self, name: str) -> list[str]:
        canon = self.canonical(name)
        return sorted(a for a, target in self._aliases.items() if target == canon)

    def __len__(self) -> int:
        return len(self._fns)

    def __contains__(self, name: str) -> bool:
        return self.has(name)

    @classmethod
    def from_module(cls, module) -> "ProcessRegistry":
        """Build a registry from a scaffolded package exposing ``REGISTRY``.

        ``REGISTRY`` must be a ``{name: process_fn}`` mapping. Names that resolve
        to the same function object are treated as aliases of one canonical name
        (the shortest spelling wins as canonical).
        """
        mapping: dict[str, ProcessFn] = getattr(module, "REGISTRY", {})
        by_fn: dict[int, list[str]] = {}
        fns: dict[int, ProcessFn] = {}
        for name, fn in mapping.items():
            by_fn.setdefault(id(fn), []).append(name)
            fns[id(fn)] = fn

        registry = cls()
        for fn_id, names in by_fn.items():
            names_sorted = sorted(names, key=lambda n: (len(n), n))
            canonical = names_sorted[0]
            registry.register(canonical, fns[fn_id], aliases=tuple(names_sorted[1:]))
        return registry
