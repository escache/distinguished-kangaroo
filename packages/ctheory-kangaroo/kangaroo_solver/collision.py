"""Collision detection and private key recovery for Pollard's kangaroo."""

from __future__ import annotations

from dataclasses import dataclass

from .dp_parser import DistinguishedPoint
from .puzzle_db import PuzzleTarget
from .secp256k1 import (
    decompress_pubkey,
    point_add,
    recover_private_key,
    scalar_mul,
    verify_private_key,
)


@dataclass
class Collision:
  x_hex: str
  tame_distance: int
  wild_distance: int
  tame_index: int
  wild_index: int


@dataclass
class SolveResult:
    puzzle: int
    private_key: int
    private_key_hex: str
    verified: bool
    collision: Collision
    pubkey: str


@dataclass
class ClassifiedPoint:
    point: DistinguishedPoint
    herd: str  # tame | wild | unknown
    confidence: str  # high | low
    reason: str


def detect_collisions(points: list[DistinguishedPoint]) -> list[Collision]:
    """Find same-x pairs with tame/wild assignments."""
    by_x: dict[int, list[DistinguishedPoint]] = {}
    for p in points:
        by_x.setdefault(p.x, []).append(p)

    collisions: list[Collision] = []
    for x, group in by_x.items():
        if len(group) < 2:
            continue
        for i, a in enumerate(group):
            for b in group[i + 1 :]:
                if a.herd == "tame" and b.herd == "wild" and a.distance is not None and b.distance is not None:
                    collisions.append(
                        Collision(
                            x_hex=format(x, "064x"),
                            tame_distance=a.distance,
                            wild_distance=b.distance,
                            tame_index=a.index,
                            wild_index=b.index,
                        )
                    )
                elif b.herd == "tame" and a.herd == "wild" and a.distance is not None and b.distance is not None:
                    collisions.append(
                        Collision(
                            x_hex=format(x, "064x"),
                            tame_distance=b.distance,
                            wild_distance=a.distance,
                            tame_index=b.index,
                            wild_index=a.index,
                        )
                    )
    return collisions


def try_all_collisions(points: list[DistinguishedPoint], k1: int) -> list[tuple[Collision, int]]:
    """
  When herd labels are unknown, try all same-x pairs assigning
  one as tame and one as wild.
  """
    results: list[tuple[Collision, int]] = []
    by_x: dict[int, list[DistinguishedPoint]] = {}
    for p in points:
        by_x.setdefault(p.x, []).append(p)

    for x, group in by_x.items():
        if len(group) < 2:
            continue
        for i, a in enumerate(group):
            for b in group[i + 1 :]:
                if a.distance is None or b.distance is None:
                    continue
                for tame, wild in ((a, b), (b, a)):
                    col = Collision(
                        x_hex=format(x, "064x"),
                        tame_distance=tame.distance,
                        wild_distance=wild.distance,
                        tame_index=tame.index,
                        wild_index=wild.index,
                    )
                    d = recover_private_key(k1, tame.distance, wild.distance)
                    results.append((col, d))
    return results


def classify_point_for_puzzle(
    point: DistinguishedPoint, target: PuzzleTarget
) -> ClassifiedPoint:
    """Check if DP lies on tame path (k1+d)*G or wild path Q+d*G."""
    if not target.public_key:
        return ClassifiedPoint(point, "unknown", "low", "puzzle has no public key")

    q = decompress_pubkey(target.public_key)

    distances: list[int] = []
    if point.distance is not None:
        distances.append(point.distance)
    if point.metadata_bits:
        meta = point.metadata_bits
        for width in (32, 64, 128):
            if len(meta) >= width:
                distances.append(int(meta[:width], 2))

    for dist in distances:
        tame_pt = scalar_mul(target.range_min + dist)
        if tame_pt and tame_pt[0] == point.x:
            return ClassifiedPoint(
                point, "tame", "high", f"matches (k1+{dist})*G for puzzle #{target.number}"
            )
        wild_pt = point_add(q, scalar_mul(dist))
        if wild_pt and wild_pt[0] == point.x:
            return ClassifiedPoint(
                point, "wild", "high", f"matches Q+{dist}*G for puzzle #{target.number}"
            )

    return ClassifiedPoint(point, "unknown", "low", "no tame/wild path match for known distances")


def solve_from_collision(
    target: PuzzleTarget, collision: Collision
) -> SolveResult:
    d = recover_private_key(target.range_min, collision.tame_distance, collision.wild_distance)
    verified = verify_private_key(d, target.public_key)
    return SolveResult(
        puzzle=target.number,
        private_key=d,
        private_key_hex=format(d, "064x"),
        verified=verified,
        collision=collision,
        pubkey=target.public_key,
    )


def find_verified_key_for_puzzle(
    points: list[DistinguishedPoint], target: PuzzleTarget
) -> SolveResult | None:
    """Exhaustive collision attempt against a puzzle target."""
    if not target.public_key:
        return None

    # Classify points first
    classified = [classify_point_for_puzzle(p, target) for p in points]
    typed_points: list[DistinguishedPoint] = []
    for c in classified:
        p = DistinguishedPoint(
            index=c.point.index,
            x=c.point.x,
            bit_offset=c.point.bit_offset,
            distance=c.point.distance,
            herd=c.herd if c.herd != "unknown" else None,
            metadata_bits=c.point.metadata_bits,
            metadata_len=c.point.metadata_len,
        )
        typed_points.append(p)

    for collision in detect_collisions(typed_points):
        result = solve_from_collision(target, collision)
        if result.verified and target.range_min <= result.private_key <= target.range_max:
            return result

    for collision, d in try_all_collisions(
        [p for p in points if p.distance is not None], target.range_min
    ):
        if verify_private_key(d, target.public_key) and target.range_min <= d <= target.range_max:
            return solve_from_collision(target, collision)

    return None
