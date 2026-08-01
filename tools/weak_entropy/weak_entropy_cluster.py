"""MT19937 256-bit cluster wallets (Milk Sad update #13)."""

from __future__ import annotations

from kangaroo_solver.secp256k1 import N
from weak_entropy_prng import mt19937_bytes
from weak_entropy_wallet import p2sh_p2wpkh_from_privkey

KNOWN_CLUSTER = [
    "36BcfU1eM3G5BUaQk8aofgvANzVwcBuzJt",
    "36BYNHckzC6K9LxgFi9ufb5CKYDSM9HqxD",
    "36ciJQsX3chTs9Nzz2J79E7L23jsNHjTez",
]

CLUSTER_OFFSETS = (0, 32, 64, 96, 128, 160, 192, 224, 256, 288)


def cluster_privkey_at_offset(seed_u32: int, round_offset: int) -> bytes:
    raw = mt19937_bytes(seed_u32, 32, round_offset)
    k = int.from_bytes(raw, "big") % N
    if k == 0:
        k = 1
    return k.to_bytes(32, "big")


def cluster_p2sh_at_offset(seed_u32: int, round_offset: int) -> str:
    return p2sh_p2wpkh_from_privkey(cluster_privkey_at_offset(seed_u32, round_offset))


def cluster_candidates(seed_u32: int) -> list[tuple[int, str]]:
    max_end = max(CLUSTER_OFFSETS) + 32
    stream = mt19937_bytes(seed_u32, max_end, 0)
    out: list[tuple[int, str]] = []
    for off in CLUSTER_OFFSETS:
        raw = stream[off : off + 32]
        k = int.from_bytes(raw, "big") % N
        if k == 0:
            k = 1
        out.append((off, p2sh_p2wpkh_from_privkey(k.to_bytes(32, "big"))))
    return out


def find_seed_for_address(target: str, seed_max: int = 500_000) -> tuple[int, int] | None:
    for seed in range(seed_max):
        for off in CLUSTER_OFFSETS:
            if cluster_p2sh_at_offset(seed, off) == target:
                return seed, off
    return None
