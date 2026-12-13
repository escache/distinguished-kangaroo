"""Rust backends — implement modules on the kangaroo_fast base."""

from __future__ import annotations

from typing import Any

from ..kangaroo import pollard_kangaroo_fast
from ..wrapped_kangaroo import d1_kangaroo
from .base import BackendName, rust_base_available


class RustHerdStepBackend:
    name = "herd_step"
    backend: BackendName = "rust"

    def available(self) -> bool:
        return rust_base_available()

    def describe(self) -> dict[str, Any]:
        return {
            "module": self.name,
            "backend": self.backend,
            "impl": "rust/kangaroo_fast::KangarooHerd",
            "available": self.available(),
            "role": "BASE",
        }


class RustD1SearchBackend:
    name = "d1_search"
    backend: BackendName = "rust"

    def available(self) -> bool:
        return rust_base_available()

    def describe(self) -> dict[str, Any]:
        return {
            "module": self.name,
            "backend": self.backend,
            "impl": "pollard_kangaroo_fast → kangaroo_fast herd",
            "available": self.available(),
            "role": "uses BASE",
        }

    def search(
        self,
        pubkey_or_q: str,
        lo: int,
        hi: int,
        *,
        max_wild_steps: int | None = None,
        seed: int = 0,
    ) -> Any:
        kwargs: dict[str, Any] = {"seed": seed}
        if max_wild_steps is not None:
            kwargs["max_wild_steps"] = max_wild_steps
        return pollard_kangaroo_fast(pubkey_or_q, lo, hi, **kwargs)

    def search_d1_slot(
        self,
        pubkey_hex: str,
        r1: int,
        c1: int,
        d1_lo: int,
        d1_hi: int,
        *,
        max_wild_steps: int | None = None,
        seed: int = 0,
    ) -> int | None:
        return d1_kangaroo(
            pubkey_hex, r1, c1, d1_lo, d1_hi,
            max_wild_steps=max_wild_steps, seed=seed,
        )
