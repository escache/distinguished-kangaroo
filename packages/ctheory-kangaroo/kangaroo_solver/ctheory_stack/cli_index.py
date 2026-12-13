"""L0 — Cubic Layer Index (CLI): structural codec over ``decompose_full``."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ..ctheory import FullDecomp, decompose_full, reconstruct_full
from ..secp256k1 import verify_private_key
from ..set_bits import CliFingerprint, cli_fingerprint


@dataclass(frozen=True)
class CubicLayerIndex:
    """Typed CLI object: lossless re-encoding of ``k``, not a KDF."""

    decomp: FullDecomp
    fingerprint: CliFingerprint
    n: int

    @classmethod
    def encode(cls, k: int, n: int) -> CubicLayerIndex:
        d = decompose_full(k)
        return cls(decomp=d, fingerprint=cli_fingerprint(k, n), n=n)

    def reconstruct(self) -> int:
        return reconstruct_full(self.decomp)

    def verify(self, pubkey_hex: str) -> bool:
        return verify_private_key(self.reconstruct(), pubkey_hex)

    def as_dict(self) -> dict[str, Any]:
        return {
            "layer": "L0",
            "n": self.n,
            "decomp": self.decomp.as_dict(),
            "fingerprint": {
                "tuple": list(self.fingerprint.as_tuple()),
                "g3": self.fingerprint.g3,
                "c1": self.fingerprint.c1,
                "c2": self.fingerprint.c2,
                "d1_ratio_q": self.fingerprint.d1_ratio_q,
                "pop_d1": self.fingerprint.pop_d1,
                "mask_lo16": self.fingerprint.mask_lo16,
            },
        }
