"""Exact range-derived cubic parameter inventory for all locally unsolved puzzles.

Run: python3 -m research.analysis.unknown_parameter_inventory_20261020
"""

import csv
import hashlib
import json
import random
from pathlib import Path

from kangaroo_solver.ctheory import cubic_split, decompose_extended
from kangaroo_solver.puzzle_db import load_puzzles


ROOT = Path(__file__).resolve().parents[2]
OUT_JSON = ROOT / "output" / "unknown_parameter_inventory_20261020.json"
OUT_CSV = ROOT / "output" / "unknown_parameter_inventory_20261020.csv"
BASE58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def address_hash160(address: str) -> str:
    value = 0
    for char in address:
        value = 58 * value + BASE58.index(char)
    raw = value.to_bytes(25, "big")
    checksum = hashlib.sha256(hashlib.sha256(raw[:-4]).digest()).digest()[:4]
    assert raw[0] == 0 and checksum == raw[-4:]
    return raw[1:21].hex()


def possible_gamma(xlo: int, xhi: int) -> list[int]:
    """All cubic coefficient values as integer x traverses [xlo,xhi]."""
    if xlo > xhi:
        raise ValueError("empty interval")
    slo = cubic_split(xlo)[0]
    shi = cubic_split(xhi)[0]
    if shi - slo > 1000:
        # Every interior cube-root band is complete. For s>=4, c is 0..3.
        assert slo >= 4
        return [0, 1, 2, 3]
    found = set()
    for s in range(slo, shi + 1):
        left = max(xlo, s**3)
        right = min(xhi, (s + 1) ** 3 - 1)
        if left <= right:
            sq = s * s
            if sq == 0:
                found.add(0)
            else:
                found.update(range((left - s**3) // sq, (right - s**3) // sq + 1))
    return sorted(found)


def record(p, solved_numbers):
    low = decompose_extended(p.range_min)
    high = decompose_extended(p.range_max)
    parents = {
        1: (p.range_min, p.range_max),
        2: (low["r1"], high["r1"]),
        3: (low["r2"], high["r2"]),
        **{level: (low[f"s{level-1}"], high[f"s{level-1}"]) for level in range(4, 10)},
    }
    coeff = {f"g{level}": possible_gamma(*parents[level]) for level in range(1, 10)}
    anchors = {name: [low[name], high[name]] for name in ("r1", "r2", *(f"s{i}" for i in range(3, 10)))}
    if p.public_key:
        target_hash = hashlib.new("ripemd160", hashlib.sha256(bytes.fromhex(p.public_key)).digest()).hexdigest()
        assert target_hash == p.hash160
    assert address_hash160(p.address) == p.hash160
    return {
        "n": p.number,
        "address": p.address,
        "hash160": p.hash160,
        "public_key": p.public_key,
        "previous_solved_n": max((n for n in solved_numbers if n < p.number), default=None),
        "keyspace_bits": p.number - 1,
        "public_key_known": bool(p.public_key),
        "generic_work_exponent": (p.number - 1) / 2 if p.public_key else p.number - 1,
        "anchors": anchors,
        "coefficients": coeff,
        "fixed_coefficients": [name for name, values in coeff.items() if len(values) == 1],
        "r2_possible_count": high["r2"] - low["r2"] + 1,
    }


def self_check():
    rng = random.Random(20261020)
    for _ in range(1000):
        a = rng.randrange(1, 5000)
        b = min(5000, a + rng.randrange(0, 100))
        assert possible_gamma(a, b) == sorted({cubic_split(x)[1] for x in range(a, b + 1)})


def main():
    self_check()
    all_puzzles = load_puzzles()
    puzzles = [p for p in all_puzzles if not p.private_key]
    solved_numbers = [p.number for p in all_puzzles if p.private_key]
    rows = [record(p, solved_numbers) for p in puzzles]
    assert len(rows) == 77
    assert sum(row["public_key_known"] for row in rows) == 5
    fields = ["n", "address", "hash160", "public_key", "previous_solved_n",
              "keyspace_bits", "public_key_known", "generic_work_exponent", "r2_possible_count"]
    fields += [f"{name}_lo" for name in ("r1", "r2", *(f"s{i}" for i in range(3, 10)))]
    fields += [f"{name}_hi" for name in ("r1", "r2", *(f"s{i}" for i in range(3, 10)))]
    fields += [f"g{i}_set" for i in range(1, 10)]
    with OUT_CSV.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            flat = {key: row[key] for key in fields[:9]}
            for name, bounds in row["anchors"].items():
                flat[f"{name}_lo"], flat[f"{name}_hi"] = bounds
            for name, values in row["coefficients"].items():
                flat[f"{name}_set"] = ",".join(map(str, values))
            writer.writerow(flat)
    summary = {
        "unknown_count": len(rows),
        "known_public_key_count": sum(r["public_key_known"] for r in rows),
        "address_only_count": sum(not r["public_key_known"] for r in rows),
        "known_public_key_tiers": [r["n"] for r in rows if r["public_key_known"]],
        "lowest_generic_work_address_only": min((r for r in rows if not r["public_key_known"]), key=lambda r: r["generic_work_exponent"])["n"],
        "lowest_generic_work_public_key": min((r for r in rows if r["public_key_known"]), key=lambda r: r["generic_work_exponent"])["n"],
        "fixed_g3_count": sum(len(r["coefficients"]["g3"]) == 1 for r in rows),
        "fixed_g4_count": sum(len(r["coefficients"]["g4"]) == 1 for r in rows),
        "fixed_g5_count": sum(len(r["coefficients"]["g5"]) == 1 for r in rows),
        "all_fixed_s5_to_s9": all(all(r["anchors"][f"s{i}"] == [1, 1] for i in range(5, 10)) for r in rows),
    }
    OUT_JSON.write_text(json.dumps({"summary": summary, "rows": rows}, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    print(OUT_JSON)
    print(OUT_CSV)


if __name__ == "__main__":
    main()
