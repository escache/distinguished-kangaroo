"""Frozen slot contract: every hunt job is Σ(N) + Hunt Slot + BEC only.

This is the product surface — not a fused formula.  C-Theory emits HuntSlots;
BEC attests bounds; the Rust kangaroo_fast base (then CUDA modules) executes;
PWSK may reweight budgets without changing geometry.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from .bec import BEC_SCHEMA_VERSION, build_bec_envelope, enrich_config, finalize_manifest
from .tier_discipline import ALLOWED_D1_PRESETS, ALLOWED_PHASE3_ALGORITHMS, validate_manifest

__all__ = [
    "SLOT_CONTRACT_VERSION",
    "REQUIRED_SLOT_FIELDS",
    "SlotContractSpec",
    "assert_slot_fields",
    "attach_contract_metadata",
    "seal_manifest_for_gpu",
    "ensure_config_contract",
    "empty_bec_stub",
    "contract_banner",
]

SLOT_CONTRACT_VERSION = "1.1.0"

REQUIRED_SLOT_FIELDS = (
    "id",
    "r2",
    "c2",
    "delta2",
    "r1",
    "c1",
    "d1_lo",
    "d1_hi",
    "d1_preset",
)


@dataclass(frozen=True)
class SlotContractSpec:
    """Declarative freeze of what a scheduled hunt job may contain."""

    version: str = SLOT_CONTRACT_VERSION
    puzzle: int = 135
    layers: tuple[str, ...] = ("sigma", "hunt_slot", "bec")
    allowed_algorithms: tuple[str, ...] = tuple(sorted(ALLOWED_PHASE3_ALGORITHMS))
    allowed_d1_presets: tuple[str, ...] = tuple(sorted(ALLOWED_D1_PRESETS))
    base_executor: str = "rust/kangaroo_fast"
    cuda_modules: str = "cuda/ctheory_modules/"
    excluded: tuple[str, ...] = (
        "glv",
        "osint_executor",
        "shor_executor",
        "weak_entropy_executor",
        "wrapped_ct",
        "trailing_as_key",
        "blind_ratio",
    )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def assert_slot_fields(config: dict[str, Any]) -> list[str]:
    """Return human-readable problems for missing required HuntSlot fields."""
    return [f"missing field {f}" for f in REQUIRED_SLOT_FIELDS if config.get(f) is None]


def attach_contract_metadata(manifest: dict[str, Any], *, puzzle: int = 135) -> dict[str, Any]:
    """Stamp a manifest with the frozen slot-contract descriptor."""
    out = dict(manifest)
    out["slot_contract"] = SlotContractSpec(puzzle=puzzle).to_dict()
    return out


def seal_manifest_for_gpu(
    manifest: dict[str, Any],
    *,
    puzzle: int = 135,
) -> dict[str, Any]:
    """Finalize BEC digest + contract stamp, then validate.

    Raises ``ValueError`` if Tier discipline / slot contract fails.
    """
    sealed = attach_contract_metadata(manifest, puzzle=puzzle)
    if "bec" in sealed:
        finalize_manifest(sealed)
    report = validate_manifest(sealed, puzzle=puzzle)
    if not report.ok:
        msgs = "; ".join(f.message for f in report.findings if f.severity == "error")
        raise ValueError(f"slot contract gate failed: {msgs}")
    sealed["tier_discipline"] = report.to_dict()
    return sealed


def ensure_config_contract(
    config: dict[str, Any],
    slot: dict[str, Any],
    n: int,
) -> dict[str, Any]:
    """Enrich a single config with CLI partial + algorithm defaults."""
    cfg = enrich_config(config, slot, n)
    cfg.setdefault("algorithm", "d1_kangaroo")
    if cfg.get("phase3_mode") == "d1":
        cfg["algorithm"] = "d1_kangaroo"
    problems = assert_slot_fields(cfg)
    if problems:
        raise ValueError("incomplete hunt slot: " + "; ".join(problems))
    return cfg


def empty_bec_stub(
    *,
    puzzle: int,
    tier: str,
    d1_preset: str,
    pubkey: str,
    address: str,
    k_lo: int,
    k_hi: int,
) -> dict[str, Any]:
    """BEC envelope helper for tests / dry-run manifests."""
    return build_bec_envelope(
        n=puzzle,
        tier=tier,
        d1_preset=d1_preset,
        d1_phase=1 if d1_preset == "two_phase_high_n" else None,
        pubkey=pubkey,
        address=address,
        k_lo=k_lo,
        k_hi=k_hi,
    )


def contract_banner() -> str:
    spec = SlotContractSpec()
    return (
        f"slot_contract v{spec.version}: "
        f"{' + '.join(spec.layers)} only | "
        f"base={spec.base_executor} | "
        f"algos={list(spec.allowed_algorithms)} | "
        f"d1={list(spec.allowed_d1_presets)} | "
        f"excluded={list(spec.excluded)}"
    )
