"""L2 — Hunt Slot: atomic bounded-ECDLP work unit."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from ..ctheory import kangaroo_ops, phase3_q_from_r1

Phase3Mode = Literal["d1", "d1_kangaroo", "pwsk"]


@dataclass(frozen=True)
class HuntSlot:
    """Minimal GPU/CPU job: Σ(N) parameters + D1 interval (no Tier-III methods)."""

    puzzle: int
    pubkey: str
    r2: int
    c2: int
    delta2: int
    r1: int
    c1: int
    d1_lo: int
    d1_hi: int
    d1_preset: str
    priority: int = 0
    id: int = 0
    d1_phase: int = 1
    phase3_mode: Phase3Mode = "d1_kangaroo"
    r2_label: str = ""
    algorithm: str = "d1_kangaroo"
    pwsk_budget: int | None = None
    pwsk_weight: float | None = None

    @property
    def width(self) -> int:
        return max(0, self.d1_hi - self.d1_lo + 1)

    @property
    def width_bits(self) -> int:
        return self.width.bit_length() if self.width else 0

    @property
    def ops_bits(self) -> float:
        if self.width <= 1:
            return 0.0
        return round(math.log2(kangaroo_ops(math.log2(self.width))), 2)

    def q_hex(self) -> str:
        """Phase-3 target pubkey Q = P − (R1³ + C1·R1²)·G."""
        return phase3_q_from_r1(self.pubkey, self.r1, self.c1)

    def to_kangaroo_config_text(self) -> str:
        return f"{self.d1_lo:x}\n{self.d1_hi:x}\n{self.q_hex()}\n"

    def as_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["layer"] = "L2"
        d["width"] = self.width
        d["width_bits"] = self.width_bits
        d["ops_bits"] = self.ops_bits
        return d

    @classmethod
    def from_export_config(
        cls,
        cfg: dict[str, Any],
        *,
        puzzle: int,
        pubkey: str,
    ) -> HuntSlot:
        algo = str(cfg.get("algorithm") or cfg.get("phase3_mode") or "d1_kangaroo")
        if algo in {"d1", "d1_kangaroo"}:
            algo = "d1_kangaroo"
        return cls(
            puzzle=puzzle,
            pubkey=pubkey,
            r2=int(cfg["r2"]),
            c2=int(cfg.get("c2", 0)),
            delta2=int(cfg.get("delta2", 0)),
            r1=int(cfg["r1"]),
            c1=int(cfg["c1"]),
            d1_lo=int(cfg["d1_lo"]),
            d1_hi=int(cfg["d1_hi"]),
            d1_preset=str(cfg.get("d1_preset") or "full"),
            priority=int(cfg.get("priority", 0)),
            id=int(cfg.get("id", 0)),
            d1_phase=int(cfg.get("d1_phase") or 1),
            phase3_mode="d1_kangaroo",
            r2_label=str(cfg.get("r2_label") or ""),
            algorithm=algo,
            pwsk_budget=cfg.get("pwsk_budget"),
            pwsk_weight=cfg.get("pwsk_weight"),
        )


@dataclass
class HuntPlan:
    """Ordered list of HuntSlots with cost summary."""

    puzzle: int
    slots: list[HuntSlot] = field(default_factory=list)
    tier: str = "narrow"
    d1_preset: str = "two_phase_high_n"
    notes: list[str] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.slots)

    @property
    def total_ops_bits_est(self) -> float:
        if not self.slots:
            return 0.0
        # Mean per-slot ops (wall-planning when slots are similar width).
        return round(sum(s.ops_bits for s in self.slots) / len(self.slots), 2)

    @property
    def total_ops_bits_sum_est(self) -> float:
        """log₂(Σ 2^ops_bits) — combined cost if every slot is searched."""
        if not self.slots:
            return 0.0
        total = sum(2.0 ** s.ops_bits for s in self.slots)
        return round(math.log2(total), 2) if total > 0 else 0.0

    def as_dict(self) -> dict[str, Any]:
        return {
            "layer": "L2_plan",
            "puzzle": self.puzzle,
            "tier": self.tier,
            "d1_preset": self.d1_preset,
            "count": self.count,
            "ops_bits_per_slot": self.total_ops_bits_est,
            "ops_bits_sum_est": self.total_ops_bits_sum_est,
            "notes": self.notes,
            "slots": [s.as_dict() for s in self.slots],
        }
