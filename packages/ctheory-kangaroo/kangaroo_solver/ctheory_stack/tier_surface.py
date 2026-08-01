"""L1 — Tier Surface Σ(N): calibrated search planner (not a proof system)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

from ..bec import sigma_calibration
from ..ctheory import fused_r2
from ..d1_narrowing import (
    D1Interval,
    D1NarrowPreset,
    HIGH_N_D1_RATIO_MAX,
    HIGH_N_D1_RATIO_MIN,
    narrowed_d1_interval,
    two_phase_d1_intervals,
)
from ..research import NARROW_PRESETS, resolve_narrowed_r2

R2Preset = Literal[
    "full",
    "two_phase",
    "fused_1pct",
    "fused_3pct",
    "drop_g3_3",
    "gamma3_seq",
    "gamma3_1",
]


@dataclass(frozen=True)
class TierSurface:
    """Σ(N) — versioned narrowing surface for puzzle tier ``n``."""

    n: int
    fused_r2: float
    d1_ratio_lo: float
    d1_ratio_hi: float
    r2_preset: str
    d1_preset: D1NarrowPreset
    calibration: dict[str, Any]

    @classmethod
    def for_puzzle(
        cls,
        n: int,
        *,
        r2_preset: R2Preset | str = "two_phase",
        d1_preset: D1NarrowPreset = "two_phase_high_n",
    ) -> TierSurface:
        return cls(
            n=n,
            fused_r2=fused_r2(n),
            d1_ratio_lo=HIGH_N_D1_RATIO_MIN,
            d1_ratio_hi=HIGH_N_D1_RATIO_MAX,
            r2_preset=r2_preset,
            d1_preset=d1_preset,
            calibration=sigma_calibration(),
        )

    def narrow_r2(self) -> tuple[int, ...]:
        if self.r2_preset in NARROW_PRESETS or self.r2_preset == "two_phase":
            return resolve_narrowed_r2(self.n, self.r2_preset)
        return resolve_narrowed_r2(self.n, "two_phase")

    def narrow_d1(
        self,
        r1: int,
        c1: int,
        k_lo: int,
        k_hi: int,
        *,
        phase: int = 1,
    ) -> list[D1Interval]:
        if self.d1_preset == "two_phase_high_n":
            p1, low, high = two_phase_d1_intervals(r1, c1, k_lo, k_hi)
            if phase == 1:
                return [p1]
            out = [iv for iv in (low, high) if iv is not None]
            return out or [p1]
        return [narrowed_d1_interval(r1, c1, k_lo, k_hi, self.d1_preset, phase=phase)]

    def as_dict(self) -> dict[str, Any]:
        return {
            "layer": "L1",
            "n": self.n,
            "fused_r2": self.fused_r2,
            "d1_ratio_lo": self.d1_ratio_lo,
            "d1_ratio_hi": self.d1_ratio_hi,
            "r2_preset": self.r2_preset,
            "d1_preset": self.d1_preset,
            "calibration": self.calibration,
        }
