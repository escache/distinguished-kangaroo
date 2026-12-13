"""Autonomous self-improving loop for the C-Theory hunt pipeline.

Mirrors the measure → analyse → improve pattern from :mod:`shor_sim`, but
operates on blind hunt-simulation metrics (R2 job hit, Δ2 hint hit, full slot
recovery) rather than Shor factorisation trials.
"""

from .loop import GenerationRecord, Parameters, self_improving_ctheory

__all__ = [
    "GenerationRecord",
    "Parameters",
    "self_improving_ctheory",
]
