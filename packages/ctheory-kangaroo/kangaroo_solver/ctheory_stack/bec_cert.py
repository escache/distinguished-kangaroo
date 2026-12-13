"""L4 — Bounded ECDLP Certificate (typed wrapper over ``bec``)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..bec import (
    BEC_SCHEMA_VERSION,
    attest_result,
    build_bec_envelope,
    finalize_manifest,
    slots_searched_from_configs,
)
from .hunt_slot import HuntPlan, HuntSlot


@dataclass
class BoundedECDLPCert:
    """Audit envelope: declared D1 bounds + Σ refs + optional HIT/MISS result."""

    envelope: dict[str, Any]
    schema_version: str = BEC_SCHEMA_VERSION

    @classmethod
    def from_plan(
        cls,
        plan: HuntPlan,
        *,
        pubkey: str,
        address: str,
        k_lo: int,
        k_hi: int,
    ) -> BoundedECDLPCert:
        env = build_bec_envelope(
            n=plan.puzzle,
            tier=plan.tier,
            d1_preset=plan.d1_preset,
            d1_phase=plan.slots[0].d1_phase if plan.slots else None,
            pubkey=pubkey,
            address=address,
            k_lo=k_lo,
            k_hi=k_hi,
        )
        env["slots_searched"] = [
            {
                "id": s.id,
                "r2": s.r2,
                "c2": s.c2,
                "delta2": s.delta2,
                "r1": s.r1,
                "c1": s.c1,
                "d1_lo": s.d1_lo,
                "d1_hi": s.d1_hi,
                "d1_preset": s.d1_preset,
                "d1_phase": s.d1_phase,
            }
            for s in plan.slots
        ]
        return cls(envelope=env)

    def attach_to_manifest(self, manifest: dict[str, Any]) -> dict[str, Any]:
        out = {**manifest, "bec": self.envelope}
        return finalize_manifest(out)

    def attest(
        self,
        manifest: dict[str, Any],
        *,
        result: str,
        ops_attested: float | None = None,
        k_hex: str | None = None,
    ) -> dict[str, Any]:
        return attest_result(
            manifest,
            result=result,
            ops_attested=ops_attested,
            k_hex=k_hex,
        )

    def as_dict(self) -> dict[str, Any]:
        return {"layer": "L4", "schema_version": self.schema_version, **self.envelope}


def configs_from_slots(slots: list[HuntSlot]) -> list[dict[str, Any]]:
    """Bridge typed slots → legacy export config dicts for BEC helpers."""
    return [s.as_dict() for s in slots]


def bec_slots_searched(slots: list[HuntSlot]) -> list[dict[str, Any]]:
    return slots_searched_from_configs(configs_from_slots(slots))
