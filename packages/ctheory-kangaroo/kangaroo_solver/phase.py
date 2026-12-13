"""Two-phase Pollard kangaroo: tame herd build, then wild collision search."""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path

from .reduction import dp_storage_key, optimal_dp_bits
from .secp256k1 import N, decompress_pubkey, point_add, scalar_mul, verify_private_key


@dataclass
class TamePhaseResult:
    range_min: int
    range_max: int
    dp_bits: int
    table: dict[int, int]
    kangaroos: int
    steps_per_kangaroo: int

    @property
    def dp_count(self) -> int:
        return len(self.table)


@dataclass
class WildPhaseResult:
    private_key: int | None
    wild_hops: int
    tame_hits_checked: int
    collisions_tested: int


@dataclass
class PhaseSolveResult:
    private_key: int
    range_min: int
    range_max: int
    pubkey: str
    tame: TamePhaseResult
    wild: WildPhaseResult
    verified: bool


def _jump_table(size: int = 32) -> list[int]:
    return [1 << (i % 20) for i in range(size)]


def _precompute_jumps(size: int = 32) -> tuple[list[int], list[tuple[int, int] | None]]:
    jumps = _jump_table(size)
    points = [scalar_mul(j) for j in jumps]
    return jumps, points


def _step(
    pos: tuple[int, int],
    dist: int,
    jumps: list[int],
    jump_pts: list[tuple[int, int] | None],
) -> tuple[tuple[int, int] | None, int]:
    j = jumps[pos[0] % len(jumps)]
    jp = jump_pts[pos[0] % len(jump_pts)]
    if jp is None:
        return None, dist
    return point_add(pos, jp), (dist + j) % N


def _dp_bits_for_width(width: int, dp_bits: int | None) -> int:
    return dp_bits if dp_bits is not None else optimal_dp_bits(width)


def run_tame_phase(
    range_min: int,
    range_max: int,
    *,
    dp_bits: int | None = None,
    tame_kangaroos: int = 8,
    tame_steps: int | None = None,
    seed: int = 0,
) -> TamePhaseResult:
    """Phase 1: sample [range_min, range_max] and build distinguished-point table."""
    width = range_max - range_min + 1
    dp_bits = _dp_bits_for_width(width, dp_bits)
    jumps, jump_pts = _precompute_jumps()
    rng = random.Random(seed)

    herd = max(tame_kangaroos, min(64, max(8, int(width**0.25))))
    steps = tame_steps if tame_steps is not None else min(
        500_000_000, max(200_000, int(width**0.5) * 30)
    )

    table: dict[int, int] = {}
    for _ in range(herd):
        offset = rng.randrange(0, width)
        dist = offset
        pos = scalar_mul(range_min + offset)
        if pos is None:
            continue
        for _ in range(steps):
            if (pos[0] >> (256 - dp_bits)) == 0:
                table.setdefault(dp_storage_key(pos[0]), dist)
            pos, dist = _step(pos, dist, jumps, jump_pts)
            if pos is None:
                break

    return TamePhaseResult(
        range_min=range_min,
        range_max=range_max,
        dp_bits=dp_bits,
        table=table,
        kangaroos=herd,
        steps_per_kangaroo=steps,
    )


def run_wild_phase(
    pubkey_hex: str,
    range_min: int,
    range_max: int,
    tame: TamePhaseResult,
    *,
    max_wild_steps: int = 50_000_000,
    seed: int = 0,
) -> WildPhaseResult:
    """Phase 2: walk from target pubkey Q and collide against tame table."""
    width = range_max - range_min + 1
    q = decompress_pubkey(pubkey_hex)
    jumps, jump_pts = _precompute_jumps()
    rng = random.Random(seed)
    dp_bits = tame.dp_bits

    herd = max(8, min(64, max(8, int(width**0.25))))
    hits_checked = 0
    collisions_tested = 0

    for _ in range(herd):
        dist_w = rng.randrange(0, width)
        pos_w = point_add(q, scalar_mul(dist_w))
        if pos_w is None:
            continue
        for hop in range(1, max_wild_steps + 1):
            if (pos_w[0] >> (256 - dp_bits)) == 0:
                hits_checked += 1
                tame_dist = tame.table.get(dp_storage_key(pos_w[0]))
                if tame_dist is not None:
                    collisions_tested += 1
                    k = (range_min + tame_dist - dist_w) % N
                    if range_min <= k <= range_max and verify_private_key(k, pubkey_hex):
                        return WildPhaseResult(
                            private_key=k,
                            wild_hops=hop,
                            tame_hits_checked=hits_checked,
                            collisions_tested=collisions_tested,
                        )
            pos_w, dist_w = _step(pos_w, dist_w, jumps, jump_pts)
            if pos_w is None:
                break

    return WildPhaseResult(
        private_key=None,
        wild_hops=max_wild_steps,
        tame_hits_checked=hits_checked,
        collisions_tested=collisions_tested,
    )


def solve_two_phase(
    pubkey_hex: str,
    range_min: int,
    range_max: int,
    *,
    dp_bits: int | None = None,
    max_wild_steps: int = 50_000_000,
    tame_kangaroos: int = 8,
    tame_steps: int | None = None,
    seed: int = 0,
) -> PhaseSolveResult | None:
    """Run tame phase then wild phase; return verified key on collision."""
    tame = run_tame_phase(
        range_min,
        range_max,
        dp_bits=dp_bits,
        tame_kangaroos=tame_kangaroos,
        tame_steps=tame_steps,
        seed=seed,
    )
    if not tame.table:
        return None

    wild = run_wild_phase(
        pubkey_hex,
        range_min,
        range_max,
        tame,
        max_wild_steps=max_wild_steps,
        seed=seed + 1,
    )
    if wild.private_key is None:
        return None

    return PhaseSolveResult(
        private_key=wild.private_key,
        range_min=range_min,
        range_max=range_max,
        pubkey=pubkey_hex,
        tame=tame,
        wild=wild,
        verified=verify_private_key(wild.private_key, pubkey_hex),
    )


def export_tame_table(tame: TamePhaseResult, path: Path | str) -> Path:
    """Export tame DP table for GPU merge or split-phase runs."""
    path = Path(path)
    payload = {
        "phase": "tame",
        "range_min": f"{tame.range_min:x}",
        "range_max": f"{tame.range_max:x}",
        "dp_bits": tame.dp_bits,
        "kangaroos": tame.kangaroos,
        "steps_per_kangaroo": tame.steps_per_kangaroo,
        "dp_count": tame.dp_count,
        "points": [
            {"x": f"{x:064x}", "distance": dist}
            for x, dist in sorted(tame.table.items())
        ],
    }
    path.write_text(json.dumps(payload, indent=2))
    return path


def load_tame_table(path: Path | str) -> TamePhaseResult:
    """Load tame table produced by export_tame_table or GPU merge."""
    data = json.loads(Path(path).read_text())
    table = {int(p["x"], 16): int(p["distance"]) for p in data["points"]}
    return TamePhaseResult(
        range_min=int(data["range_min"], 16),
        range_max=int(data["range_max"], 16),
        dp_bits=int(data["dp_bits"]),
        table=table,
        kangaroos=int(data.get("kangaroos", 0)),
        steps_per_kangaroo=int(data.get("steps_per_kangaroo", 0)),
    )
