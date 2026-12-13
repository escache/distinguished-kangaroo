# Recovered from OpenAI ChatGPT export (2026-09-01) -- unreviewed chat code block
# Conversation: secp256k1 Curve Analysis
# Conversation ID: 6a7c6f04-6058-83e8-b7e0-30f2d469338b
# Created: 2026-08-12T13:03:01.494422+00:00  Concepts: Bitcoin puzzles; secp256k1 arithmetic
# Export path: scripts/2100--secp256k1-curve-analysis--6a7c6f04-6058-83e8-b7e0-30f2d469338b/002.py  SHA256: 7e78ae37eb3049f71ec9c2c42222d5f6787064fcee9f39003a41a10000062d57
#!/usr/bin/env python3
"""
Extended secp256k1 Group Analysis
=================================

Standalone analysis of a set of 32-byte hexadecimal values.

The script:

  * Parses candidate 256-bit values.
  * Validates field-element and private-scalar ranges.
  * Computes P_i = k_i * G.
  * Produces compressed/uncompressed public keys.
  * Determines whether each candidate is itself a valid curve x-coordinate.
  * Tests multiples of each point: 2P, 3P, 4P, 8P, 16P, 32P, 64P.
  * Tests consecutive scalar differences.
  * Tests k[i+1] = a*k[i] + c (mod n).
  * Searches for candidate x-coordinate cross-membership.
  * Searches pairwise P_i +/- P_j relationships.
  * Searches x((k_i +/- k_j)G) against the candidate set.
  * Searches small scalar multipliers.
  * Calculates Hamming distances and bit-length transitions.
  * Writes JSON and CSV output.
  * Produces a ranked relationship report.

NO external Bitcoin library is required.

Python 3.9+ recommended.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import re
import sys
from dataclasses import asdict, dataclass
from itertools import combinations
from typing import Dict, List, Optional, Tuple


# ============================================================================
# secp256k1 PARAMETERS
# ============================================================================

P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F

N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141

A = 0

B = 7

Gx = (
    0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798
)

Gy = (
    0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8
)

G = (Gx, Gy)


# ============================================================================
# INPUT VALUES
#
# Replace the values below with your 65 values if necessary.
#
# The script accepts:
#
#   64 hexadecimal characters
#   optional 0x prefix
#
# Whitespace and underscores are tolerated.
# ============================================================================

HEX_VALUES = [
    # Paste your 65 32-byte hexadecimal strings here.
    #
    # Example:
    # "0123456789abcdef" * 4,
]


# ============================================================================
# DATA STRUCTURES
# ============================================================================

Point = Optional[Tuple[int, int]]


@dataclass
class Candidate:
    index: int
    hex_value: str
    value: int
    bit_length: int
    valid_field_element: bool
    valid_scalar: bool
    valid_curve_x: bool
    curve_y_values: List[str]
    public_key_compressed: Optional[str]
    public_key_uncompressed: Optional[str]


@dataclass
class Relationship:
    score: float
    relation_type: str
    i: int
    j: Optional[int]
    k: Optional[int]
    detail: str


# ============================================================================
# BASIC UTILITIES
# ============================================================================

def normalize_hex(value: str) -> str:
    """Normalize a hexadecimal value."""

    value = value.strip().lower()

    if value.startswith("0x"):
        value = value[2:]

    value = value.replace("_", "")
    value = re.sub(r"\s+", "", value)

    if not value:
        raise ValueError("Empty hexadecimal value")

    if not re.fullmatch(r"[0-9a-f]+", value):
        raise ValueError(f"Invalid hexadecimal value: {value}")

    if len(value) > 64:
        raise ValueError(
            f"Value exceeds 256 bits ({len(value)} hex characters): {value}"
        )

    return value.zfill(64)


def hamming_distance(a: int, b: int) -> int:
    return (a ^ b).bit_count()


def xor_distance(a: int, b: int) -> int:
    return hamming_distance(a, b)


def popcount(x: int) -> int:
    return x.bit_count()


# ============================================================================
# MODULAR ARITHMETIC
# ============================================================================

def inverse_mod(x: int, modulus: int) -> int:
    x %= modulus

    if x == 0:
        raise ZeroDivisionError("No modular inverse for zero")

    return pow(x, -1, modulus)


# ============================================================================
# ELLIPTIC CURVE OPERATIONS
# ============================================================================

def is_on_curve(point: Point) -> bool:
    if point is None:
        return True

    x, y = point

    if not (0 <= x < P and 0 <= y < P):
        return False

    return (y * y - (x * x * x + 7)) % P == 0


def point_neg(point: Point) -> Point:
    if point is None:
        return None

    x, y = point

    if y == 0:
        return (x, 0)

    return (x, (-y) % P)


def point_add(p1: Point, p2: Point) -> Point:
    """
    Affine secp256k1 point addition.
    """

    if p1 is None:
        return p2

    if p2 is None:
        return p1

    x1, y1 = p1
    x2, y2 = p2

    # P + (-P) = infinity
    if x1 == x2 and (y1 + y2) % P == 0:
        return None

    if p1 == p2:
        if y1 == 0:
            return None

        numerator = (3 * x1 * x1) % P
        denominator = (2 * y1) % P

    else:
        numerator = (y2 - y1) % P
        denominator = (x2 - x1) % P

    slope = numerator * inverse_mod(denominator, P) % P

    x3 = (slope * slope - x1 - x2) % P

    y3 = (slope * (x1 - x3) - y1) % P

    result = (x3, y3)

    assert is_on_curve(result)

    return result


def scalar_mult(k: int, point: Point = G) -> Point:
    """
    Double-and-add scalar multiplication.
    """

    if point is None:
        return None

    k %= N

    if k == 0:
        return None

    result = None
    addend = point

    while k:
        if k & 1:
            result = point_add(result, addend)

        addend = point_add(addend, addend)

        k >>= 1

    return result


# ============================================================================
# CURVE X-COORDINATE TEST
# ============================================================================

def sqrt_mod_secp256k1(value: int) -> Optional[int]:
    """
    Since P % 4 == 3:

        sqrt(a) = a^((P+1)/4) mod P

    when a is a quadratic residue.
    """

    value %= P

    if value == 0:
        return 0

    y = pow(value, (P + 1) // 4, P)

    if (y * y) % P != value:
        return None

    return y


def curve_y_values(x: int) -> List[int]:
    if not (0 <= x < P):
        return []

    rhs = (pow(x, 3, P) + 7) % P

    y = sqrt_mod_secp256k1(rhs)

    if y is None:
        return []

    if y == 0:
        return [0]

    return [y, P - y]


def is_valid_x(x: int) -> bool:
    return bool(curve_y_values(x))


# ============================================================================
# PUBLIC KEY ENCODING
# ============================================================================

def compressed_pubkey(point: Point) -> Optional[str]:
    if point is None:
        return None

    x, y = point

    prefix = "02" if y % 2 == 0 else "03"

    return prefix + f"{x:064x}"


def uncompressed_pubkey(point: Point) -> Optional[str]:
    if point is None:
        return None

    x, y = point

    return "04" + f"{x:064x}{y:064x}"


# ============================================================================
# HASHING
# ============================================================================

def hash160(data: bytes) -> bytes:
    sha = hashlib.sha256(data).digest()

    try:
        ripemd = hashlib.new("ripemd160")
    except ValueError:
        return b""

    ripemd.update(sha)

    return ripemd.digest()


# ============================================================================
# BASE58
# ============================================================================

BASE58_ALPHABET = (
    "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
)


def base58_encode(data: bytes) -> str:
    number = int.from_bytes(data, "big")

    result = ""

    while number:
        number, remainder = divmod(number, 58)

        result = BASE58_ALPHABET[remainder] + result

    leading_zeroes = 0

    for byte in data:
        if byte == 0:
            leading_zeroes += 1
        else:
            break

    return "1" * leading_zeroes + result


def base58check(version: int, payload: bytes) -> str:
    raw = bytes([version]) + payload

    checksum = hashlib.sha256(
        hashlib.sha256(raw).digest()
    ).digest()[:4]

    return base58_encode(raw + checksum)


def p2pkh_address(point: Point, compressed: bool = True) -> Optional[str]:
    if point is None:
        return None

    if compressed:
        pub = bytes.fromhex(compressed_pubkey(point))
    else:
        pub = bytes.fromhex(uncompressed_pubkey(point))

    h160 = hash160(pub)

    if not h160:
        return None

    # Mainnet P2PKH
    return base58check(0x00, h160)


# ============================================================================
# INPUT VALIDATION
# ============================================================================

def parse_candidates(values: List[str]) -> List[int]:
    parsed = []

    for i, value in enumerate(values, 1):
        try:
            normalized = normalize_hex(value)
            parsed.append(int(normalized, 16))
        except Exception as exc:
            raise ValueError(
                f"Candidate {i} cannot be parsed: {exc}"
            ) from exc

    return parsed


# ============================================================================
# INDIVIDUAL CANDIDATE ANALYSIS
# ============================================================================

def analyze_candidates(values: List[int]) -> List[Candidate]:
    results = []

    for i, value in enumerate(values, 1):

        field_valid = 0 <= value < P

        scalar_valid = 1 <= value < N

        ys = curve_y_values(value) if field_valid else []

        point = scalar_mult(value) if scalar_valid else None

        results.append(
            Candidate(
                index=i,
                hex_value=f"{value:064x}",
                value=value,
                bit_length=value.bit_length(),
                valid_field_element=field_valid,
                valid_scalar=scalar_valid,
                valid_curve_x=bool(ys),
                curve_y_values=[f"{y:064x}" for y in ys],
                public_key_compressed=compressed_pubkey(point),
                public_key_uncompressed=uncompressed_pubkey(point),
            )
        )

    return results


# ============================================================================
# CANDIDATE LOOKUP TABLES
# ============================================================================

def candidate_maps(values: List[int]):

    value_to_indices: Dict[int, List[int]] = {}

    for i, value in enumerate(values, 1):
        value_to_indices.setdefault(value, []).append(i)

    return value_to_indices


# ============================================================================
# MULTIPLE-POINT ANALYSIS
# ============================================================================

def analyze_multiples(
    values: List[int],
    multipliers: List[int],
):
    output = []

    candidate_set = set(values)

    for i, k in enumerate(values, 1):

        if not (1 <= k < N):
            continue

        base = scalar_mult(k)

        if base is None:
            continue

        entry = {
            "index": i,
            "scalar": f"{k:064x}",
            "multiples": {},
        }

        for multiplier in multipliers:

            point = scalar_mult(multiplier, base)

            if point is None:
                continue

            x, y = point

            x_hex = f"{x:064x}"

            matches = [
                j + 1
                for j, value in enumerate(values)
                if value == x
            ]

            entry["multiples"][str(multiplier)] = {
                "x": x_hex,
                "y": f"{y:064x}",
                "compressed": compressed_pubkey(point),
                "candidate_x_matches": matches,
            }

        output.append(entry)

    return output


# ============================================================================
# CONSECUTIVE SCALAR ANALYSIS
# ============================================================================

def analyze_consecutive(values: List[int]):

    results = []

    for i in range(len(values) - 1):

        a = values[i]
        b = values[i + 1]

        delta = (b - a) % N

        doubled = (2 * a) % N

        ratio = None

        if a % N != 0:
            ratio = (b * inverse_mod(a, N)) % N

        relation = {
            "from_index": i + 1,
            "to_index": i + 2,
            "a": f"{a:064x}",
            "b": f"{b:064x}",
            "difference_mod_n": f"{delta:064x}",
            "double_a_mod_n": f"{doubled:064x}",
            "equals_2a": b % N == doubled,
            "equals_2a_plus_1": b % N == (doubled + 1) % N,
            "equals_2a_minus_1": b % N == (doubled - 1) % N,
            "ratio_b_over_a_mod_n": (
                f"{ratio:064x}" if ratio is not None else None
            ),
            "hamming_distance": hamming_distance(a, b),
            "xor": f"{a ^ b:064x}",
            "bit_length_a": a.bit_length(),
            "bit_length_b": b.bit_length(),
            "bit_length_delta": b.bit_length() - a.bit_length(),
        }

        results.append(relation)

    return results


# ============================================================================
# AFFINE / SMALL-MULTIPLIER RELATIONSHIPS
# ============================================================================

def analyze_small_scalar_relations(
    values: List[int],
    multipliers: List[int],
):

    results = []

    value_to_indices = candidate_maps(values)

    for i, a in enumerate(values, 1):

        for multiplier in multipliers:

            target = (a * multiplier) % N

            matches = value_to_indices.get(target, [])

            if matches:
                for j in matches:
                    if i == j:
                        continue

                    results.append(
                        {
                            "from": i,
                            "to": j,
                            "multiplier": multiplier,
                            "relation": f"k{j} = {multiplier} * k{i} mod n",
                        }
                    )

    return results


# ============================================================================
# X-COORDINATE CROSS-MEMBERSHIP
# ============================================================================

def analyze_x_membership(values: List[int]):

    value_to_indices = candidate_maps(values)

    results = []

    for i, k in enumerate(values, 1):

        if not (1 <= k < N):
            continue

        point = scalar_mult(k)

        if point is None:
            continue

        x, y = point

        matches = value_to_indices.get(x, [])

        for j in matches:

            results.append(
                {
                    "scalar_index": i,
                    "candidate_x_index": j,
                    "scalar": f"{k:064x}",
                    "public_point_x": f"{x:064x}",
                    "public_point_y": f"{y:064x}",
                    "relation": f"x(k{i}G) = k{j}",
                }
            )

    return results


# ============================================================================
# PAIRWISE GROUP RELATIONSHIPS
# ============================================================================

def analyze_pairwise_group_operations(
    values: List[int],
    max_pairs: Optional[int] = None,
):

    """
    For each pair:

        P_i + P_j
        P_i - P_j

    determine whether the resulting x-coordinate is one of the
    original 65 candidate values.

    """

    value_to_indices = candidate_maps(values)

    points = {}

    for i, k in enumerate(values, 1):

        if 1 <= k < N:
            points[i] = scalar_mult(k)

    pairs_done = 0

    results = []

    for i, j in combinations(points.keys(), 2):

        if max_pairs is not None and pairs_done >= max_pairs:
            break

        pi = points[i]
        pj = points[j]

        if pi is None or pj is None:
            continue

        # Addition
        add_point = point_add(pi, pj)

        if add_point is not None:

            x, y = add_point

            matches = value_to_indices.get(x, [])

            if matches:
                for k in matches:
                    results.append(
                        {
                            "i": i,
                            "j": j,
                            "operation": "P_i + P_j",
                            "candidate_index": k,
                            "x": f"{x:064x}",
                            "y": f"{y:064x}",
                        }
                    )

        # Subtraction
        sub_point = point_add(pi, point_neg(pj))

        if sub_point is not None:

            x, y = sub_point

            matches = value_to_indices.get(x, [])

            if matches:
                for k in matches:
                    results.append(
                        {
                            "i": i,
                            "j": j,
                            "operation": "P_i - P_j",
                            "candidate_index": k,
                            "x": f"{x:064x}",
                            "y": f"{y:064x}",
                        }
                    )

        pairs_done += 1

    return results


# ============================================================================
# SCALAR SUM / DIFFERENCE X SEARCH
# ============================================================================

def analyze_scalar_sum_difference(values: List[int]):

    value_to_indices = candidate_maps(values)

    results = []

    for i, j in combinations(range(len(values)), 2):

        a = values[i]
        b = values[j]

        if not (1 <= a < N and 1 <= b < N):
            continue

        sums = {
            "sum": (a + b) % N,
            "difference_ab": (a - b) % N,
            "difference_ba": (b - a) % N,
        }

        for operation, scalar in sums.items():

            point = scalar_mult(scalar)

            if point is None:
                continue

            x, y = point

            matches = value_to_indices.get(x, [])

            if matches:
                for k in matches:
                    results.append(
                        {
                            "i": i + 1,
                            "j": j + 1,
                            "operation": operation,
                            "scalar": f"{scalar:064x}",
                            "x": f"{x:064x}",
                            "matched_candidate": k,
                        }
                    )

    return results


# ============================================================================
# BIT PATTERN ANALYSIS
# ============================================================================

def analyze_bits(values: List[int]):

    results = []

    for i, value in enumerate(values, 1):

        bits = f"{value:0256b}"

        results.append(
            {
                "index": i,
                "bit_length": value.bit_length(),
                "leading_zero_bits": 256 - value.bit_length(),
                "ones": bits.count("1"),
                "zeros": bits.count("0"),
                "density": bits.count("1") / 256,
                "low_8_bits": value & 0xFF,
                "low_16_bits": value & 0xFFFF,
                "low_32_bits": value & 0xFFFFFFFF,
            }
        )

    return results


# ============================================================================
# HAMMING MATRIX
# ============================================================================

def analyze_hamming_pairs(values: List[int]):

    results = []

    for i, j in combinations(range(len(values)), 2):

        distance = hamming_distance(values[i], values[j])

        results.append(
            {
                "i": i + 1,
                "j": j + 1,
                "hamming_distance": distance,
                "xor": f"{values[i] ^ values[j]:064x}",
            }
        )

    return results


# ============================================================================
# RELATIONSHIP SCORING
# ============================================================================

def score_relationships(
    values: List[int],
    consecutive,
    small_relations,
    x_membership,
    pairwise_group,
    scalar_sum_difference,
    multiples,
):

    relationships: List[Relationship] = []

    # Strong: exact x-coordinate cross-membership
    for r in x_membership:
        relationships.append(
            Relationship(
                score=1000,
                relation_type="x-coordinate membership",
                i=r["scalar_index"],
                j=r["candidate_x_index"],
                k=None,
                detail=r["relation"],
            )
        )

    # Strong: group operation produces candidate x
    for r in pairwise_group:
        relationships.append(
            Relationship(
                score=900,
                relation_type="group operation",
                i=r["i"],
                j=r["j"],
                k=r["candidate_index"],
                detail=r["operation"],
            )
        )

    # Scalar sum/difference produces candidate x
    for r in scalar_sum_difference:
        relationships.append(
            Relationship(
                score=850,
                relation_type="scalar sum/difference → x",
                i=r["i"],
                j=r["j"],
                k=r["matched_candidate"],
                detail=r["operation"],
            )
        )

    # Exact small multipliers
    for r in small_relations:

        multiplier = r["multiplier"]

        score = 800 - min(multiplier, 100)

        relationships.append(
            Relationship(
                score=score,
                relation_type="small scalar multiplier",
                i=r["from"],
                j=r["to"],
                k=None,
                detail=r["relation"],
            )
        )

    # Consecutive doubling relationships
    for r in consecutive:

        if r["equals_2a"]:
            relationships.append(
                Relationship(
                    score=700,
                    relation_type="consecutive doubling",
                    i=r["from_index"],
                    j=r["to_index"],
                    k=None,
                    detail="k[i+1] = 2*k[i] mod n",
                )
            )

        if r["equals_2a_plus_1"]:
            relationships.append(
                Relationship(
                    score=650,
                    relation_type="consecutive doubling + 1",
                    i=r["from_index"],
                    j=r["to_index"],
                    k=None,
                    detail="k[i+1] = 2*k[i] + 1 mod n",
                )
            )

        if r["equals_2a_minus_1"]:
            relationships.append(
                Relationship(
                    score=650,
                    relation_type="consecutive doubling - 1",
                    i=r["from_index"],
                    j=r["to_index"],
                    k=None,
                    detail="k[i+1] = 2*k[i] - 1 mod n",
                )
            )

    # Multiple point candidate-x matches
    for entry in multiples:

        i = entry["index"]

        for multiplier, result in entry["multiples"].items():

            matches = result["candidate_x_matches"]

            for j in matches:

                relationships.append(
                    Relationship(
                        score=600,
                        relation_type="multiple-point x membership",
                        i=i,
                        j=j,
                        k=int(multiplier),
                        detail=(
                            f"x({multiplier} * P_{i}) = candidate_{j}"
                        ),
                    )
                )

    relationships.sort(
        key=lambda r: (
            -r.score,
            r.i,
            r.j if r.j is not None else -1,
        )
    )

    return relationships


# ============================================================================
# SUMMARY
# ============================================================================

def build_summary(
    values,
    candidates,
    consecutive,
    small_relations,
    x_membership,
    pairwise_group,
    scalar_sum_difference,
    relationships,
):

    field_count = sum(
        c.valid_field_element for c in candidates
    )

    scalar_count = sum(
        c.valid_scalar for c in candidates
    )

    x_count = sum(
        c.valid_curve_x for c in candidates
    )

    return {
        "candidate_count": len(values),
        "valid_field_elements": field_count,
        "valid_private_scalars": scalar_count,
        "valid_curve_x_coordinates": x_count,
        "curve_x_percentage": (
            100 * x_count / len(values)
            if values else 0
        ),
        "expected_random_x_percentage": 50.0,
        "x_coordinate_excess_over_50pct": (
            x_count / len(values) - 0.5
            if values else 0
        ),
        "consecutive_relationships": len(consecutive),
        "small_scalar_relationships": len(small_relations),
        "x_coordinate_memberships": len(x_membership),
        "pairwise_group_matches": len(pairwise_group),
        "scalar_sum_difference_matches": len(
            scalar_sum_difference
        ),
        "total_scored_relationships": len(relationships),
        "unique_high_strength_relationships": len(
            {
                (
                    r.relation_type,
                    r.i,
                    r.j,
                    r.k,
                )
                for r in relationships
            }
        ),
    }


# ============================================================================
# CSV EXPORT
# ============================================================================

def write_csv(path: str, rows: List[dict]):

    if not rows:
        return

    keys = sorted(
        {
            key
            for row in rows
            for key in row.keys()
        }
    )

    with open(
        path,
        "w",
        newline="",
        encoding="utf-8",
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=keys,
        )

        writer.writeheader()

        writer.writerows(rows)


# ============================================================================
# PRINTING
# ============================================================================

def print_header(title: str):

    print()
    print("=" * 80)
    print(title)
    print("=" * 80)


def print_summary(summary):

    print_header("SUMMARY")

    for key, value in summary.items():
        print(f"{key:45} {value}")


def print_candidates(candidates):

    print_header("CANDIDATES")

    for c in candidates:

        print(
            f"{c.index:02d} "
            f"{c.hex_value} "
            f"field={c.valid_field_element} "
            f"scalar={c.valid_scalar} "
            f"x={c.valid_curve_x} "
            f"bits={c.bit_length}"
        )


def print_relationships(relationships, limit=100):

    print_header(
        f"STRONGEST RELATIONSHIPS — TOP {min(limit, len(relationships))}"
    )

    if not relationships:
        print("No relationships found.")
        return

    for number, r in enumerate(
        relationships[:limit],
        1,
    ):

        print(
            f"{number:04d}. "
            f"score={r.score:5.1f} "
            f"{r.relation_type:35} "
            f"i={r.i:02d} "
            f"j={r.j if r.j is not None else '-':>2} "
            f"k={r.k if r.k is not None else '-':>3} "
            f"{r.detail}"
        )


# ============================================================================
# MAIN
# ============================================================================

def main():

    if not HEX_VALUES:

        print(
            "\nERROR: HEX_VALUES is empty.\n\n"
            "Paste your 65 hexadecimal values into HEX_VALUES "
            "near the top of this script.\n"
        )

        sys.exit(1)

    print_header("secp256k1 EXTENDED GROUP ANALYSIS")

    print(f"Curve prime p : {P:064x}")
    print(f"Group order n : {N:064x}")
    print(f"Generator Gx  : {Gx:064x}")
    print(f"Generator Gy  : {Gy:064x}")

    print("\nParsing candidates...")

    values = parse_candidates(HEX_VALUES)

    print(f"Loaded {len(values)} candidates.")

    # ------------------------------------------------------------------------
    # Candidate analysis
    # ------------------------------------------------------------------------

    candidates = analyze_candidates(values)

    print_candidates(candidates)

    # ------------------------------------------------------------------------
    # Consecutive relationships
    # ------------------------------------------------------------------------

    print_header("CONSECUTIVE SCALAR ANALYSIS")

    consecutive = analyze_consecutive(values)

    for r in consecutive:

        if (
            r["equals_2a"]
            or r["equals_2a_plus_1"]
            or r["equals_2a_minus_1"]
        ):

            print(
                f"FOUND: {r['from_index']} -> "
                f"{r['to_index']} "
                f"distance={r['hamming_distance']} "
                f"double={r['equals_2a']} "
                f"+1={r['equals_2a_plus_1']} "
                f"-1={r['equals_2a_minus_1']}"
            )

    # ------------------------------------------------------------------------
    # Small scalar relationships
    # ------------------------------------------------------------------------

    small_multipliers = [
        2,
        3,
        4,
        5,
        6,
        7,
        8,
        9,
        10,
        11,
        12,
        16,
        32,
        64,
        128,
        256,
        512,
        1024,
    ]

    small_relations = analyze_small_scalar_relations(
        values,
        small_multipliers,
    )

    print_header("SMALL SCALAR RELATIONSHIPS")

    if small_relations:

        for r in small_relations:
            print(
                f"FOUND: {r['relation']}"
            )

    else:
        print("No exact small-multiplier scalar relationships.")

    # ------------------------------------------------------------------------
    # Actual point generation
    # ------------------------------------------------------------------------

    print_header("GENERATING P_i = k_i G")

    points = {}

    for i, k in enumerate(values, 1):

        if not (1 <= k < N):
            continue

        point = scalar_mult(k)

        points[i] = point

        print(
            f"P_{i:02d}: "
            f"x={point[0]:064x} "
            f"y={point[1]:064x} "
            f"compressed={compressed_pubkey(point)}"
        )

    # ------------------------------------------------------------------------
    # X-coordinate membership
    # ------------------------------------------------------------------------

    print_header("X-COORDINATE CROSS-MEMBERSHIP")

    x_membership = analyze_x_membership(values)

    if x_membership:

        for r in x_membership:
            print(
                f"FOUND: {r['relation']}"
            )

    else:

        print(
            "No candidate value equals x(k_i G)."
        )

    # ------------------------------------------------------------------------
    # Multiples
    # ------------------------------------------------------------------------

    multipliers = [
        2,
        3,
        4,
        8,
        16,
        32,
        64,
        128,
        256,
    ]

    print_header("POINT MULTIPLE ANALYSIS")

    multiples = analyze_multiples(
        values,
        multipliers,
    )

    multiple_matches = []

    for entry in multiples:

        for multiplier, result in entry["multiples"].items():

            if result["candidate_x_matches"]:

                multiple_matches.append(
                    (
                        entry["index"],
                        int(multiplier),
                        result["candidate_x_matches"],
                    )
                )

    if multiple_matches:

        for i, multiplier, matches in multiple_matches:

            print(
                f"FOUND: x({multiplier} * P_{i}) "
                f"matches candidate(s) {matches}"
            )

    else:

        print(
            "No multiple-point x-coordinate "
            "cross-memberships found."
        )

    # ------------------------------------------------------------------------
    # Pairwise group operations
    # ------------------------------------------------------------------------

    print_header(
        "PAIRWISE GROUP ANALYSIS: P_i +/- P_j"
    )

    pairwise_group = analyze_pairwise_group_operations(
        values
    )

    if pairwise_group:

        for r in pairwise_group:

            print(
                f"FOUND: "
                f"x(P_{r['i']} {r['operation'][3:]} P_{r['j']}) "
                f"= candidate_{r['candidate_index']}"
            )

    else:

        print(
            "No pairwise group-operation x-coordinate "
            "matches found."
        )

    # ------------------------------------------------------------------------
    # Scalar sums / differences
    # ------------------------------------------------------------------------

    print_header(
        "SCALAR SUM / DIFFERENCE → CURVE X ANALYSIS"
    )

    scalar_sum_difference = (
        analyze_scalar_sum_difference(values)
    )

    if scalar_sum_difference:

        for r in scalar_sum_difference:

            print(
                f"FOUND: "
                f"candidate {r['matched_candidate']} "
                f"= x(({r['operation']})G) "
                f"using {r['i']} and {r['j']}"
            )

    else:

        print(
            "No scalar sum/difference x-coordinate "
            "matches found."
        )

    # ------------------------------------------------------------------------
    # Bit analysis
    # ------------------------------------------------------------------------

    print_header("BIT PATTERN ANALYSIS")

    bit_analysis = analyze_bits(values)

    for r in bit_analysis:

        print(
            f"{r['index']:02d}: "
            f"bits={r['bit_length']:3d} "
            f"leading_zeroes={r['leading_zero_bits']:3d} "
            f"ones={r['ones']:3d} "
            f"density={r['density']:.4f}"
        )

    # ------------------------------------------------------------------------
    # Hamming distances
    # ------------------------------------------------------------------------

    print_header("CONSECUTIVE HAMMING DISTANCES")

    for r in consecutive:

        print(
            f"{r['from_index']:02d} -> "
            f"{r['to_index']:02d}: "
            f"Hamming={r['hamming_distance']:3d} "
            f"bit_delta={r['bit_length_delta']:+4d}"
        )

    # ------------------------------------------------------------------------
    # Scoring
    # ------------------------------------------------------------------------

    relationships = score_relationships(
        values,
        consecutive,
        small_relations,
        x_membership,
        pairwise_group,
        scalar_sum_difference,
        multiples,
    )

    summary = build_summary(
        values,
        candidates,
        consecutive,
        small_relations,
        x_membership,
        pairwise_group,
        scalar_sum_difference,
        relationships,
    )

    print_summary(summary)

    print_relationships(
        relationships,
        limit=100,
    )

    # ------------------------------------------------------------------------
    # JSON output
    # ------------------------------------------------------------------------

    output = {
        "curve": {
            "name": "secp256k1",
            "p": f"{P:064x}",
            "n": f"{N:064x}",
            "a": f"{A:064x}",
            "b": f"{B:064x}",
            "Gx": f"{Gx:064x}",
            "Gy": f"{Gy:064x}",
        },

        "summary": summary,

        "candidates": [
            asdict(c)
            for c in candidates
        ],

        "consecutive": consecutive,

        "small_scalar_relationships": small_relations,

        "x_coordinate_memberships": x_membership,

        "multiples": multiples,

        "pairwise_group_operations": pairwise_group,

        "scalar_sum_difference": scalar_sum_difference,

        "bit_analysis": bit_analysis,

        "relationships": [
            asdict(r)
            for r in relationships
        ],
    }

    json_path = "secp256k1_extended_analysis.json"

    with open(
        json_path,
        "w",
        encoding="utf-8",
    ) as f:

        json.dump(
            output,
            f,
            indent=2,
        )

    # ------------------------------------------------------------------------
    # CSV files
    # ------------------------------------------------------------------------

    write_csv(
        "secp256k1_candidates.csv",
        [
            asdict(c)
            for c in candidates
        ],
    )

    write_csv(
        "secp256k1_consecutive.csv",
        consecutive,
    )

    write_csv(
        "secp256k1_small_scalar_relations.csv",
        small_relations,
    )

    write_csv(
        "secp256k1_x_membership.csv",
        x_membership,
    )

    write_csv(
        "secp256k1_pairwise_group.csv",
        pairwise_group,
    )

    write_csv(
        "secp256k1_scalar_sum_difference.csv",
        scalar_sum_difference,
    )

    write_csv(
        "secp256k1_bit_analysis.csv",
        bit_analysis,
    )

    write_csv(
        "secp256k1_relationships.csv",
        [
            asdict(r)
            for r in relationships
        ],
    )

    # ------------------------------------------------------------------------
    # Final report
    # ------------------------------------------------------------------------

    report_path = "secp256k1_extended_report.txt"

    with open(
        report_path,
        "w",
        encoding="utf-8",
    ) as f:

        f.write(
            "secp256k1 EXTENDED ANALYSIS REPORT\n"
        )

        f.write(
            "=" * 80 + "\n\n"
        )

        for key, value in summary.items():

            f.write(
                f"{key}: {value}\n"
            )

        f.write(
            "\n\nSTRONGEST RELATIONSHIPS\n"
        )

        f.write(
            "-" * 80 + "\n"
        )

        for number, r in enumerate(
            relationships[:200],
            1,
        ):

            f.write(
                f"{number:04d} "
                f"score={r.score} "
                f"type={r.relation_type} "
                f"i={r.i} "
                f"j={r.j} "
                f"k={r.k} "
                f"{r.detail}\n"
            )

    # ------------------------------------------------------------------------
    # Completion
    # ------------------------------------------------------------------------

    print_header("ANALYSIS COMPLETE")

    print(
        "Generated:"
    )

    output_files = [
        json_path,
        "secp256k1_candidates.csv",
        "secp256k1_consecutive.csv",
        "secp256k1_small_scalar_relations.csv",
        "secp256k1_x_membership.csv",
        "secp256k1_pairwise_group.csv",
        "secp256k1_scalar_sum_difference.csv",
        "secp256k1_bit_analysis.csv",
        "secp256k1_relationships.csv",
        report_path,
    ]

    for filename in output_files:
        print(f"  {filename}")

    print()
    print(
        "IMPORTANT:"
    )

    print(
        "A 'valid private scalar' result only means "
        "1 <= k < n."
    )

    print(
        "The strongest evidence of an underlying "
        "secp256k1 construction is an unexpected "
        "relationship involving actual points P_i = k_i G."
    )


if __name__ == "__main__":
    main()
