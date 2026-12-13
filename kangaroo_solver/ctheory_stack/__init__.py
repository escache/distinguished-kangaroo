"""Typed C-Theory hunt stack — GPU kangaroo product surface.

Layers (see ``papers/cubic_primitive_layers.md``)::

    CLI (L0) → Σ(N) (L1) → HuntSlot[] (L2) → BEC (L4) → GPU (PSC/RC)

CPU ``kangaroo_fast`` is smoke-only. Production executor is GPU.
"""

from __future__ import annotations

from .bec_cert import BoundedECDLPCert
from .cli_index import CubicLayerIndex
from .hunt_slot import HuntPlan, HuntSlot
from .hunt_stack import HuntStack, compose_hunt_stack
from .ports import PORTS
from .shortcuts import Shortcut, apply_shortcuts, apply_pwsk_to_plan, recommend_executor_for_slot, stack_ops_accounting
from .tier_surface import TierSurface

__all__ = [
    "BoundedECDLPCert",
    "CubicLayerIndex",
    "HuntPlan",
    "HuntSlot",
    "HuntStack",
    "PORTS",
    "Shortcut",
    "TierSurface",
    "apply_shortcuts",
    "apply_pwsk_to_plan",
    "compose_hunt_stack",
    "recommend_executor_for_slot",
    "stack_ops_accounting",
]
